"""Writer phong cách VLXP (DEV-TCGEN-003): dòng section, mã công thức, COUNTIF sống."""

from __future__ import annotations

from io import BytesIO

import pytest
from openpyxl import load_workbook

from app.export import excel_writer_vlxp as w
from app.export.default_columns_vlxp import (
    BUILTIN_VLXP_SHEET_NAME,
    BUILTIN_VLXP_TEMPLATE_PATH,
    HEADER_ROW,
)
from app.schemas.case import CaseSet, TestCase


@pytest.fixture
def vlxp_bytes() -> bytes:
    case_set = CaseSet(
        screen_name="Danh mục khóa học",
        ticket="VLMS-1",
        case_prefix="DMKH_",
        cases=[
            TestCase(
                group="A",
                title="Kiểm tra mặc định",
                section="Giao diện > Giao diện chung",
                steps=["Truy cập hệ thống", "Kiểm tra hiển thị"],
                expected="1. Hiển thị đúng thiết kế",
            ),
            TestCase(
                group="B",
                title="Kiểm tra bắt buộc",
                section="Kiểm tra validate > Text Tên",
                steps=["Bỏ trống Tên", "Bấm Lưu"],
                expected="1. Báo lỗi",
            ),
            TestCase(
                group="B",
                title="",  # dòng biến thể — bỏ trống Mục đích
                section="Kiểm tra validate > Text Tên",
                precondition="Nhập 256 ký tự",
                steps=["Nhập quá dài", "Lưu"],
                expected="1. Chặn",
            ),
        ],
    )
    content, _ = w.build_xlsx_vlxp(
        case_set,
        template_path=BUILTIN_VLXP_TEMPLATE_PATH,
        sheet_name=BUILTIN_VLXP_SHEET_NAME,
        header_row=HEADER_ROW,
        author="QA",
    )
    return content


def _sheet(content: bytes):
    return load_workbook(BytesIO(content))[BUILTIN_VLXP_SHEET_NAME]


def test_tien_to_ma_duoc_thay_vao_o_B3(vlxp_bytes: bytes) -> None:
    assert _sheet(vlxp_bytes)["B3"].value == "DMKH_"


def test_khoi_thong_ke_van_la_cong_thuc_countif(vlxp_bytes: bytes) -> None:
    ws = _sheet(vlxp_bytes)
    assert str(ws["B4"].value).startswith("=COUNTIF")
    assert str(ws["B7"].value).startswith("=COUNTA")


def test_dong_section_khong_co_ma_dong_case_dung_cong_thuc(vlxp_bytes: bytes) -> None:
    ws = _sheet(vlxp_bytes)
    # 11,12 là section (Giao diện / Giao diện chung); 13 là case đầu tiên
    assert ws.cell(row=11, column=1).data_type == "s"
    assert ws.cell(row=13, column=1).data_type == "f"
    assert ws.cell(row=13, column=2).value == "Kiểm tra mặc định"


def test_dong_bien_the_bo_trong_muc_dich_van_co_ma(vlxp_bytes: bytes) -> None:
    ws = _sheet(vlxp_bytes)
    # 14,15 section (Kiểm tra validate / Text Tên); 16 case, 17 biến thể (Mục đích rỗng)
    assert ws.cell(row=17, column=1).data_type == "f"  # vẫn có công thức mã
    assert ws.cell(row=17, column=2).value in (None, "")  # Mục đích để trống
    assert ws.cell(row=17, column=5).value == "1. Chặn"


def test_dong_section_long_nhau_thut_le_theo_cay(vlxp_bytes: bytes) -> None:
    ws = _sheet(vlxp_bytes)
    assert ws.cell(row=11, column=1).value == "Giao diện"
    assert ws.cell(row=12, column=1).value == "    Giao diện chung"
