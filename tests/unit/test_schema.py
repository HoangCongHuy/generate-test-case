"""Lược đồ `CaseSet` — trục xoay của hệ thống (SRS Phụ lục A)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.schemas.case import CaseSet, TestCase, caseset_json_schema


def _case(**kwargs) -> dict:
    return {
        "code": "TC-E1",
        "group": "E",
        "title": "Lưu thành công",
        "expected": "Dữ liệu được ghi",
        **kwargs,
    }


def test_ma_case_sai_dinh_dang_bi_tu_choi() -> None:
    for bad in ("E1", "TC-Z1", "TC-E", "case-1"):
        with pytest.raises(ValidationError):
            TestCase(**_case(code=bad))


def test_ma_case_duoc_chuan_hoa_chu_hoa() -> None:
    assert TestCase(**_case(code="tc-e1")).code == "TC-E1"


def test_ten_nhom_tu_dien_khi_mo_hinh_bo_trong() -> None:
    assert TestCase(**_case()).group_name == "Lưu thành công"


def test_nhom_ngoai_A_H_bi_tu_choi() -> None:
    with pytest.raises(ValidationError):
        TestCase(**_case(group="Z"))


def test_do_uu_tien_va_loai_gioi_han_gia_tri() -> None:
    with pytest.raises(ValidationError):
        TestCase(**_case(priority="Rất cao"))
    with pytest.raises(ValidationError):
        TestCase(**_case(case_type="edge"))


def test_canh_bao_nhom_bat_buoc_thieu() -> None:
    case_set = CaseSet(screen_name="X", cases=[TestCase(**_case())])
    assert case_set.missing_required_groups() == ["F", "G"]


def test_danh_lai_ma_theo_nhom() -> None:
    case_set = CaseSet(
        screen_name="X",
        cases=[
            TestCase(**_case(code="TC-E9")),
            TestCase(**_case(code="TC-G5", group="G")),
            TestCase(**_case(code="TC-E3")),
        ],
    )
    case_set.renumber()
    assert [c.code for c in case_set.cases] == ["TC-E1", "TC-G1", "TC-E2"]


def test_danh_lai_ma_vlxp_tuan_tu() -> None:
    case_set = CaseSet(
        screen_name="X",
        case_prefix="DMKH_",
        cases=[
            TestCase(**_case(code="", group="A")),
            TestCase(**_case(code="", group="E")),
            TestCase(**_case(code="", group="E")),
        ],
    )
    case_set.renumber("vlxp")
    assert [c.code for c in case_set.cases] == ["DMKH_1", "DMKH_2", "DMKH_3"]


def test_ma_vlxp_va_ma_rong_duoc_chap_nhan() -> None:
    assert TestCase(**_case(code="DMKH_12")).code == "DMKH_12"
    assert TestCase(**_case(code="")).code == ""
    tc = TestCase(**_case(code="", section="Validate > Dropdown"))
    assert tc.section == "Validate > Dropdown"


def test_vlxp_prefix_mac_dinh_sinh_ma_hop_le() -> None:
    """Model bỏ trống prefix → mặc định 'TC_' phải qua được validator khi dựng lại (to_case_set)."""
    case_set = CaseSet(screen_name="X", cases=[TestCase(**_case(code="", group="E"))])
    case_set.renumber("vlxp")
    code = case_set.cases[0].code
    assert code == "TC_1"
    TestCase(**_case(code=code))  # không được raise


def test_json_schema_khong_con_tham_chieu_long_nhau() -> None:
    """Vài nhà cung cấp không chấp nhận `$ref`."""
    schema = caseset_json_schema()
    assert "$defs" not in schema
    assert "$ref" not in str(schema)
    assert set(schema["properties"]) >= {"screen_name", "cases", "skipped_groups"}
