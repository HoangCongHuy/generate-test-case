"""Bài kiểm thử KHÔNG ĐƯỢC PHÉP HỎNG số 4 (CODEBASE §10, SRS AC-F2, AC-F4)."""

from __future__ import annotations

from io import BytesIO

from openpyxl import load_workbook

from app.export.default_columns import (
    BUILTIN_HEADER_ROW,
    BUILTIN_SHEET_NAME,
    BUILTIN_TEMPLATE_PATH,
    COLUMN_TITLES,
)
from app.export.excel_writer import build_markdown, build_xlsx
from app.export.template_mapper import detect, normalize


def _build(case_set):
    content, unmapped = build_xlsx(
        case_set,
        template_path=BUILTIN_TEMPLATE_PATH,
        sheet_name=BUILTIN_SHEET_NAME,
        header_row=BUILTIN_HEADER_ROW,
        author="Nguyễn Văn A",
    )
    return load_workbook(BytesIO(content)), unmapped


def test_mau_mac_dinh_anh_xa_du_12_cot(case_set) -> None:
    workbook, unmapped = _build(case_set)
    assert unmapped == []
    sheet = workbook[BUILTIN_SHEET_NAME]
    titles = [c.value for c in sheet[BUILTIN_HEADER_ROW]]
    assert titles == COLUMN_TITLES


def test_xuat_ban_da_sua_khong_phai_ban_goc(case_set) -> None:
    """AC-F2 — sửa ô rồi xuất, file phải phản ánh bản đã sửa."""
    case_set.cases[0].title = "TIÊU ĐỀ ĐÃ SỬA"
    workbook, _ = _build(case_set)
    sheet = workbook[BUILTIN_SHEET_NAME]
    assert sheet.cell(row=BUILTIN_HEADER_ROW + 1, column=4).value == "TIÊU ĐỀ ĐÃ SỬA"


def test_cat_het_dong_thua_sau_case_cuoi(case_set) -> None:
    """Mẫu có 200 dòng định dạng sẵn — nộp cho khách không được thừa dòng kẻ khung rỗng."""
    workbook, _ = _build(case_set)
    sheet = workbook[BUILTIN_SHEET_NAME]
    assert sheet.max_row == BUILTIN_HEADER_ROW + len(case_set.cases)


def test_thu_vung_o_chon_ve_dung_dong_cuoi(case_set) -> None:
    workbook, _ = _build(case_set)
    sheet = workbook[BUILTIN_SHEET_NAME]
    last = BUILTIN_HEADER_ROW + len(case_set.cases)
    for validation in sheet.data_validations.dataValidation:
        for cell_range in validation.sqref.ranges:
            assert cell_range.max_row == last


def test_thay_bien_o_khoi_tieu_de(case_set) -> None:
    workbook, _ = _build(case_set)
    sheet = workbook[BUILTIN_SHEET_NAME]
    values = [c.value for row in sheet.iter_rows(min_row=1, max_row=4) for c in row if c.value]
    assert case_set.screen_name in values
    assert case_set.ticket in values
    assert not any("{{" in str(v) for v in values)


def test_doi_nhan_tieng_viet(case_set) -> None:
    """FR-7.12 — ánh xạ một chiều, chỉ lúc xuất."""
    workbook, _ = _build(case_set)
    sheet = workbook[BUILTIN_SHEET_NAME]
    loai = [sheet.cell(row=r, column=9).value for r in (6, 7)]
    assert loai == ["Bình thường", "Bất thường"]
    assert sheet.cell(row=6, column=12).value == "Chưa chạy"
    # Dữ liệu nội bộ không bị đổi theo
    assert case_set.cases[0].case_type == "normal"


def test_bước_duoc_danh_so_va_xuong_dong_trong_o(case_set) -> None:
    workbook, _ = _build(case_set)
    sheet = workbook[BUILTIN_SHEET_NAME]
    steps = sheet.cell(row=6, column=6).value
    assert steps.startswith("1. ")
    assert "\n2. " in steps
    assert sheet.cell(row=6, column=6).alignment.wrap_text


def test_do_trang_thong_tin_chung(case_set) -> None:
    workbook, _ = _build(case_set)
    sheet = workbook["Thông tin chung"]
    text = " ".join(str(c.value) for row in sheet.iter_rows() for c in row if c.value)
    assert case_set.general_preconditions[0] in text
    assert case_set.error_messages[0].message in text
    assert case_set.skipped_groups[0].reason in text


def test_chuan_hoa_ten_cot_bo_dau() -> None:
    assert normalize("Tiền điều kiện") == normalize("TIEN DIEU KIEN")
    assert normalize("  Các bước  thực hiện ") == "cac buoc thuc hien"


def test_do_dong_tieu_de_du_bi_lech() -> None:
    workbook = load_workbook(BUILTIN_TEMPLATE_PATH)
    mapping = detect(workbook[BUILTIN_SHEET_NAME])
    assert mapping.header_row == BUILTIN_HEADER_ROW
    assert mapping.mapped_count == len(COLUMN_TITLES)


def test_bi_danh_cot_cua_quan_tri() -> None:
    workbook = load_workbook(BUILTIN_TEMPLATE_PATH)
    sheet = workbook[BUILTIN_SHEET_NAME]
    sheet.cell(row=BUILTIN_HEADER_ROW, column=5, value="Điều kiện tiên quyết")
    mapping = detect(sheet, {"Điều kiện tiên quyết": "Tiền điều kiện"})
    assert mapping.column_index["precondition"] == 5


def test_xuat_markdown_co_du_phan_phu(case_set) -> None:
    text = build_markdown(case_set)
    assert "Tiền điều kiện chung" in text
    assert "Bảng tra thông báo lỗi" in text
    assert "Nhóm không sinh case và lý do" in text
    assert case_set.cases[0].code in text
