"""Sinh theo lô nhóm — đầu ra mỗi lượt ngắn lại (SRS FR-5.10).

Một lượt xin đủ tám nhóm là chỗ chạm trần `max_tokens` của model suy luận. Cắt thành nhiều
lô thì mỗi lượt chỉ còn vài nhóm, và lô nào hỏng chỉ mất nhóm của lô đó.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.prompt import builder
from app.providers.base import LLMError, ModelCapabilities, TokenUsage
from app.schemas.case import GROUP_NAMES
from app.services import generation_service


def _cases(*groups: str) -> list[dict]:
    return [
        {
            "code": f"TC-{g}1",
            "group": g,
            "title": f"Case nhóm {g}",
            "expected": "Đúng như tài liệu",
        }
        for g in groups
    ]


class _FakeProvider:
    """Trả về đúng những nhóm được xin, đọc từ chính prompt của lô."""

    def __init__(self, hong: set[str] | None = None) -> None:
        self.hong = hong or set()
        self.batches: list[list[str]] = []

    async def generate(self, request):
        xin = [g for g in GROUP_NAMES if f"**{g} — {GROUP_NAMES[g]}**" in request.user]
        self.batches.append(xin)
        if set(xin) & self.hong:
            raise LLMError("Nhà cung cấp đang gặp sự cố (HTTP 500).", http_status=500)
        return {"screen_name": "Sửa danh mục", "cases": _cases(*xin)}, TokenUsage(10, 20)


class _FakeCaseService:
    def __init__(self) -> None:
        self.appended: list[str] = []

    async def append_cases(self, session, generation, cases):
        self.appended.extend(c.code for c in cases)
        return []


class _FakeSession:
    def __init__(self) -> None:
        self.commits = 0

    async def commit(self) -> None:
        self.commits += 1


@pytest.fixture
def _gia_lap(monkeypatch):
    monkeypatch.setattr(generation_service, "TRANSIENT_BACKOFF_S", 0)
    fake = _FakeCaseService()
    monkeypatch.setattr(generation_service, "case_service", fake)
    return fake


def _generation(groups: list[str] | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        id=1,
        requested_groups=groups if groups is not None else list(GROUP_NAMES),
        provider_snapshot={"kind": "builtin"},
        model="deepseek-v4-flash",
        screen_name="Sửa danh mục",
        ticket="VLMS-3154",
        style_profile="default",
    )


async def _chay(provider, per_call: int, session=None, groups: list[str] | None = None):
    return await generation_service._generate_by_batches(
        session or _FakeSession(),
        _generation(groups),
        provider,
        builder.BuiltPrompt(system="hệ thống", user="sinh case", input_chars=10),
        ModelCapabilities(supports_json_schema=True),
        [],
        generation_service._ProfileRuntime(max_tokens=32000, groups_per_call=per_call),
    )


def test_chia_lo_phu_kin_cac_nhom_da_chon() -> None:
    tam = list(GROUP_NAMES)
    assert [g for lo in generation_service._group_batches(2, tam) for g, _ in lo] == tam
    assert len(generation_service._group_batches(2, tam)) == 4
    assert len(generation_service._group_batches(1, tam)) == 8
    assert generation_service._group_batches(2, ["E", "G"]) == [
        [("E", GROUP_NAMES["E"]), ("G", GROUP_NAMES["G"])]
    ]


async def test_moi_lo_mot_luot_goi_va_ghi_ngay(_gia_lap) -> None:
    provider = _FakeProvider()
    session = _FakeSession()
    case_set, usage, _, loi = await _chay(provider, 2, session)
    assert loi is None

    assert provider.batches == [["A", "B"], ["C", "D"], ["E", "F"], ["G", "H"]]
    assert sorted(case_set.covered_groups()) == list(GROUP_NAMES)
    assert usage.token_in == 40  # cộng dồn cả bốn lượt
    assert session.commits == 4  # ghi sau mỗi lô, không gom tới cuối
    assert len(_gia_lap.appended) == 8


async def test_mot_lo_hong_khong_keo_theo_cac_nhom_da_sinh(_gia_lap) -> None:
    case_set, _, _, loi = await _chay(_FakeProvider(hong={"C"}), 2)
    assert loi is not None  # lô hỏng vẫn được báo về cho tầng trên

    assert sorted(case_set.covered_groups()) == ["A", "B", "E", "F", "G", "H"]
    hong = {s.group: s.reason for s in case_set.skipped_groups}
    assert set(hong) == {"C", "D"}
    assert "HTTP 500" in hong["C"]


async def test_hong_het_moi_lo_thi_tra_ve_loi_kem_ly_do_tung_nhom(_gia_lap) -> None:
    """Không ném ngay: `_do_generate` còn phải ghi lý do của từng nhóm xuống CSDL."""
    case_set, _, _, loi = await _chay(_FakeProvider(hong=set(GROUP_NAMES)), 2)

    assert case_set.cases == []
    assert isinstance(loi, LLMError)
    assert [s.group for s in case_set.skipped_groups] == list(GROUP_NAMES)


async def test_chi_nhan_case_dung_nhom_da_xin(_gia_lap, monkeypatch) -> None:
    """Mô hình hay sinh lấn sang nhóm khác — nhận hết là case trùng nhau giữa các lô."""

    class _LanNhom(_FakeProvider):
        async def generate(self, request):
            xin = [g for g in GROUP_NAMES if f"**{g} — {GROUP_NAMES[g]}**" in request.user]
            self.batches.append(xin)
            lan = ["H"] if "A" in xin else []  # lô đầu lấn sang nhóm của lô sau
            return {"screen_name": "X", "cases": _cases(*xin, *lan)}, TokenUsage(1, 1)

    case_set, _, _, _ = await _chay(_LanNhom(), 4)
    assert [c.group for c in case_set.cases].count("H") == 1


async def test_chi_chia_lo_trong_pham_vi_nguoi_dung_chon(_gia_lap) -> None:
    """Nhóm không được chọn thì không có lượt gọi nào (FR-5.12)."""
    provider = _FakeProvider()
    case_set, _, _, _ = await _chay(provider, 2, groups=["B", "E", "G"])

    assert provider.batches == [["B", "E"], ["G"]]
    assert sorted(case_set.covered_groups()) == ["B", "E", "G"]
