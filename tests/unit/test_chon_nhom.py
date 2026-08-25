"""Chọn nhóm testcase cần sinh ở màn sinh (SRS FR-5.12).

Trước đây lần nào cũng xin đủ tám nhóm A–H. Chọn ít nhóm vừa đúng nhu cầu, vừa là cách rẻ
nhất để đầu ra một lượt không chạm trần `max_tokens`.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.models.generation_case import GenerationCase
from app.prompt import builder
from app.schemas.case import GROUP_NAMES
from app.services import case_service, generation_service


def _input(groups: list[str]) -> generation_service.GenerationInput:
    return generation_service.GenerationInput(
        screen_name="Sửa danh mục",
        ticket=None,
        context_preset_ids=[],
        groups=groups,
        credential_id=1,
        model=None,
        extra_note=None,
        document_text="Màn hình có trường Tên danh mục bắt buộc.",
    )


async def test_khong_chon_nhom_nao_thi_tu_choi_ngay() -> None:
    """Từ chối trước cả khi chạm CSDL, nên `session`/`user` ở đây không cần thật."""
    with pytest.raises(generation_service.GenerationRefused) as bat:
        await generation_service.create(None, None, _input([]))
    assert "ít nhất một nhóm" in str(bat.value)


async def test_nhom_la_bi_bo_qua() -> None:
    with pytest.raises(generation_service.GenerationRefused):
        await generation_service.create(None, None, _input(["Z", "khong-phai-nhom"]))


def test_doc_nhom_da_chon_theo_thu_tu_va_lan_sinh_cu_coi_nhu_ca_tam() -> None:
    doc = generation_service._requested_groups(SimpleNamespace(requested_groups=["G", "B", "B"]))
    assert doc == ["B", "G"]
    assert generation_service._requested_groups(SimpleNamespace(requested_groups=[])) == list(
        GROUP_NAMES
    )


def test_prompt_noi_ro_pham_vi_khi_chua_co_case_nao() -> None:
    base = builder.BuiltPrompt(system="hệ thống", user="sinh case", input_chars=10)
    scoped = builder.build_group_batch(
        base=base, groups=[("E", GROUP_NAMES["E"]), ("G", GROUP_NAMES["G"])], existing_codes=[]
    )
    assert "Phạm vi lần này" in scoped.user
    assert "**E — Lưu thành công**" in scoped.user
    assert "mã case đã tồn tại" not in scoped.user  # lần đầu thì không có gì để nối tiếp

    tiep = builder.build_group_batch(
        base=base, groups=[("G", GROUP_NAMES["G"])], existing_codes=["TC-E1"]
    )
    assert "TC-E1" in tiep.user


def test_nhom_bat_buoc_khong_chon_thi_khong_bi_bao_thieu() -> None:
    """Dải cảnh báo đỏ dành cho nhóm bị mô hình bỏ sót, không dành cho nhóm cố tình bỏ."""
    cases = [GenerationCase(generation_id=1, seq=1, case_code="TC-E1", group_code="E")]
    assert case_service.missing_required(cases, ["E", "F", "G"]) == ["F", "G"]
    assert case_service.missing_required(cases, ["E"]) == []
    assert case_service.missing_required(cases) == ["F", "G"]
