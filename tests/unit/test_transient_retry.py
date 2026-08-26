"""Lỗi đường truyền phải được thử lại, lỗi nội dung thì không (SRS FR-5.3, FR-10.12).

Gateway OpenCode Go trả HTTP 500 sau gần một phút chạy — hỏng ở giữa chừng, không phải
hỏng vì prompt. Thử lại tại chỗ, nhưng không được ăn mất lượt thử lại của lỗi lược đồ.
"""

from __future__ import annotations

from types import SimpleNamespace

import httpx
import pytest

from app.prompt.builder import BuiltPrompt
from app.providers.base import LLMError, ModelCapabilities, TokenUsage
from app.services import generation_service

PAYLOAD = {
    "screen_name": "Sửa danh mục",
    "cases": [{"code": "TC-E1", "group": "E", "title": "Lưu hợp lệ", "expected": "Lưu thành công"}],
}


@pytest.fixture(autouse=True)
def _khong_cho_that(monkeypatch):
    monkeypatch.setattr(generation_service, "TRANSIENT_BACKOFF_S", 0)


def _request():
    return generation_service._build_request(
        BuiltPrompt(system="hệ thống", user="sinh case", input_chars=10),
        ModelCapabilities(supports_json_schema=True),
        [],
    )


def _generation():
    return SimpleNamespace(
        provider_snapshot={"kind": "builtin"},
        model="deepseek-v4-flash",
        screen_name="Sửa danh mục",
        ticket=None,
        style_profile="default",
    )


class _FakeProvider:
    def __init__(self, *responses) -> None:
        self._responses = list(responses)
        self.calls = 0

    async def generate(self, request):
        self.calls += 1
        result = self._responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result, TokenUsage(1, 2)


def _loi_500() -> LLMError:
    return LLMError(
        "Nhà cung cấp đang gặp sự cố (HTTP 500). Thử lại sau.",
        raw='{"type":"error","error":{"type":"error","message":"Internal server error"}}',
        http_status=500,
    )


async def test_500_giua_chung_thi_goi_lai_va_van_con_nguyen_luot_thu_lai() -> None:
    provider = _FakeProvider(_loi_500(), PAYLOAD)
    case_set, _, attempts = await generation_service._call_with_retry(
        provider, _request(), _generation()
    )
    assert provider.calls == 2
    assert attempts == 1  # lượt thử lại của FR-5.3 vẫn còn nguyên cho lỗi lược đồ
    assert case_set.cases[0].code == "TC-E1"


async def test_500_lien_tiep_thi_bao_kem_nguyen_van() -> None:
    provider = _FakeProvider(_loi_500(), _loi_500())
    with pytest.raises(LLMError) as bat:
        await generation_service._call_with_retry(provider, _request(), _generation())
    assert provider.calls == generation_service.TRANSIENT_TRIES
    assert "Internal server error" in bat.value.raw


async def test_loi_400_khong_thu_lai() -> None:
    """Lỗi do nội dung gửi đi thì gọi lại chỉ tốn tiền và tốn thời gian."""
    provider = _FakeProvider(
        LLMError("Nhà cung cấp trả về lỗi HTTP 400.", raw="{}", http_status=400)
    )
    with pytest.raises(LLMError):
        await generation_service._call_with_retry(provider, _request(), _generation())
    assert provider.calls == 1


async def test_dut_mang_thanh_thong_bao_tieng_viet() -> None:
    provider = _FakeProvider(httpx.ConnectTimeout("timed out"), httpx.ConnectTimeout("timed out"))
    with pytest.raises(LLMError) as bat:
        await generation_service._call_with_retry(provider, _request(), _generation())
    assert bat.value.kind == "network"
    assert "Không gọi được nhà cung cấp" in bat.value.friendly
