"""Dựng mẫu Excel phong cách VLXP (DEV-TCGEN-003).

Sửa bố cục ở đây, KHÔNG sửa tay file .xlsx. Hợp đồng bố cục (dòng tiêu đề, ô tiền tố, cột kết
quả) khai báo ở `app/export/default_columns_vlxp.py` và được `excel_writer_vlxp.py` dùng lại.

Chạy: python scripts/build_vlxp_template.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.properties import PageSetupProperties

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.export.default_columns_vlxp import (  # noqa: E402
    BUILTIN_VLXP_TEMPLATE_PATH,
    FIRST_DATA_ROW,
    HEADER_ROW,
    LAST_COL,
    PRESTYLED_ROWS,
    RESULT_COL_LETTER,
)

SHEET_DATA = "Testcase"
SHEET_INFO = "Thông tin chung"

# (tiêu đề lá dòng 10, độ rộng, canh ngang)
LEAF_COLUMNS: list[tuple[str, int, str]] = [
    ("Mã THKT", 13, "center"),
    ("Mục đích", 34, "left"),
    ("Tiền điều kiện", 30, "left"),
    ("Bước", 42, "left"),
    ("Kỳ vọng", 44, "left"),
    ("Lần 1", 7, "center"),
    ("Lần 2", 7, "center"),
    ("Lần 3", 7, "center"),
    ("KQ hiện tại", 12, "center"),
    ("Mã lỗi", 14, "left"),
    ("Ghi chú", 26, "left"),
]
BROWSER_FIRST_COL = 6  # Lần 1
BROWSER_LAST_COL = 8  # Lần 3

C_HEADER_BG = "1F4E79"
C_HEADER_FG = "FFFFFF"
C_TITLE = "1F4E79"
C_LABEL = "595959"
C_BORDER = "BFBFBF"

FONT_BASE = "Calibri"
thin = Side(style="thin", color=C_BORDER)
BORDER_ALL = Border(left=thin, right=thin, top=thin, bottom=thin)

LAST_LETTER = get_column_letter(LAST_COL)
LAST_STAT_ROW = FIRST_DATA_ROW + PRESTYLED_ROWS - 1
RES = RESULT_COL_LETTER


def _label(ws, row: int, col: int, text: str) -> None:
    c = ws.cell(row=row, column=col, value=text)
    c.font = Font(name=FONT_BASE, size=11, bold=True, color=C_LABEL)
    c.alignment = Alignment(horizontal="left", vertical="center")


def build_data_sheet(wb: Workbook):
    ws = wb.active
    ws.title = SHEET_DATA
    ws.sheet_view.showGridLines = False

    # -- Dòng 1: tiêu đề kịch bản --------------------------------------------------
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=LAST_COL)
    t = ws.cell(row=1, column=1, value="KỊCH BẢN KIỂM THỬ")
    t.font = Font(name=FONT_BASE, size=16, bold=True, color=C_TITLE)
    t.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 28

    # -- Dòng 2–3: tên chức năng + tiền tố mã (ô B3 = {{case_prefix}}) --------------
    _label(ws, 2, 1, "Tên màn hình/Tên chức năng:")
    ws.cell(row=2, column=2, value="{{screen_name}}").font = Font(name=FONT_BASE, size=11)
    _label(ws, 3, 1, "Mã trường hợp kiểm thử:")
    ws.cell(row=3, column=2, value="{{case_prefix}}").font = Font(
        name=FONT_BASE, size=11, bold=True
    )

    # -- Dòng 4–7: khối thống kê COUNTIF (công thức sống) --------------------------
    stat_rng = f"${RES}${FIRST_DATA_ROW}:${RES}${LAST_STAT_ROW}"
    total_rng = f"$E${FIRST_DATA_ROW}:$E${LAST_STAT_ROW}"  # Kỳ vọng: chỉ dòng case, bỏ section
    stats = [
        (4, "Số THKT đạt (P):", f'=COUNTIF({stat_rng},"P")'),
        (5, "Số THKT không đạt (F):", f'=COUNTIF({stat_rng},"F")'),
        (6, "Số THKT đang xem xét (PE):", f'=COUNTIF({stat_rng},"PE")'),
        (7, "Tổng số THKT:", f"=COUNTA({total_rng})"),
    ]
    for row, label, formula in stats:
        _label(ws, row, 1, label)
        c = ws.cell(row=row, column=2, value=formula)
        c.font = Font(name=FONT_BASE, size=11)
        c.alignment = Alignment(horizontal="left", vertical="center")
    ws.cell(row=2, column=8, value="Người tạo:").font = Font(bold=True, color=C_LABEL)
    ws.cell(row=2, column=9, value="{{author}}")
    ws.cell(row=3, column=8, value="Ngày tạo:").font = Font(bold=True, color=C_LABEL)
    ws.cell(row=3, column=9, value="{{created_at}}")
    ws.row_dimensions[8].height = 8  # đệm

    # -- Dòng 9: super-header "Chrome" gộp trên ba lượt ----------------------------
    ws.merge_cells(
        start_row=9, start_column=BROWSER_FIRST_COL, end_row=9, end_column=BROWSER_LAST_COL
    )
    ch = ws.cell(row=9, column=BROWSER_FIRST_COL, value="Chrome")
    ch.font = Font(name=FONT_BASE, size=11, bold=True, color=C_HEADER_FG)
    ch.fill = PatternFill("solid", fgColor=C_HEADER_BG)
    ch.alignment = Alignment(horizontal="center", vertical="center")
    ch.border = BORDER_ALL

    # -- Dòng 10: tiêu đề lá -------------------------------------------------------
    for idx, (title, width, _align) in enumerate(LEAF_COLUMNS, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width
        c = ws.cell(row=HEADER_ROW, column=idx, value=title)
        c.font = Font(name=FONT_BASE, size=11, bold=True, color=C_HEADER_FG)
        c.fill = PatternFill("solid", fgColor=C_HEADER_BG)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDER_ALL
    ws.row_dimensions[HEADER_ROW].height = 30

    # -- Vùng dữ liệu dựng sẵn (khung + wrap) --------------------------------------
    for row in range(FIRST_DATA_ROW, LAST_STAT_ROW + 1):
        for idx, (_title, _w, align) in enumerate(LEAF_COLUMNS, start=1):
            cell = ws.cell(row=row, column=idx)
            cell.font = Font(name=FONT_BASE, size=11)
            cell.alignment = Alignment(horizontal=align, vertical="top", wrap_text=True)
            cell.border = BORDER_ALL

    # -- Ô chọn P/F/PE cho ba lượt chạy và cột KQ hiện tại -------------------------
    for col_idx in (BROWSER_FIRST_COL, BROWSER_FIRST_COL + 1, BROWSER_FIRST_COL + 2, 9):
        dv = DataValidation(type="list", formula1='"P,F,PE"', allow_blank=True, showDropDown=False)
        dv.error = "Chỉ nhận P, F hoặc PE."
        dv.errorTitle = "Giá trị không hợp lệ"
        ws.add_data_validation(dv)
        letter = get_column_letter(col_idx)
        dv.add(f"{letter}{FIRST_DATA_ROW}:{letter}{LAST_STAT_ROW}")

    ws.auto_filter.ref = f"A{HEADER_ROW}:{LAST_LETTER}{LAST_STAT_ROW}"
    ws.freeze_panes = f"B{FIRST_DATA_ROW}"
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = f"{HEADER_ROW}:{HEADER_ROW}"
    ws.print_area = f"A1:{LAST_LETTER}{LAST_STAT_ROW}"
    return ws


def build_info_sheet(wb: Workbook):
    ws = wb.create_sheet(SHEET_INFO)
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 8
    ws.column_dimensions["B"].width = 34
    ws.column_dimensions["C"].width = 60
    ws.column_dimensions["D"].width = 16

    ws.cell(row=1, column=1, value="THÔNG TIN CHUNG").font = Font(size=14, bold=True, color=C_TITLE)

    # Tiền điều kiện chung
    ws.cell(row=3, column=1, value="Tiền điều kiện chung {{general_preconditions}}").font = Font(
        bold=True, color=C_TITLE
    )
    for i, title in enumerate(["#", "Nội dung", "Ghi chú"], start=1):
        c = ws.cell(row=4, column=i, value=title)
        c.font = Font(bold=True, color=C_HEADER_FG)
        c.fill = PatternFill("solid", fgColor=C_HEADER_BG)

    # Bảng tra lỗi
    ws.cell(row=15, column=1, value="Bảng tra lỗi {{error_messages}}").font = Font(
        bold=True, color=C_TITLE
    )
    for i, title in enumerate(["#", "Trường", "Thông báo", "Ghi chú"], start=1):
        c = ws.cell(row=16, column=i, value=title)
        c.font = Font(bold=True, color=C_HEADER_FG)
        c.fill = PatternFill("solid", fgColor=C_HEADER_BG)

    # Nhóm bỏ qua
    ws.cell(row=30, column=1, value="Nhóm bỏ qua {{skipped_groups}}").font = Font(
        bold=True, color=C_TITLE
    )
    for i, title in enumerate(["Nhóm", "Tên nhóm", "Lý do", "Ghi chú"], start=1):
        c = ws.cell(row=31, column=i, value=title)
        c.font = Font(bold=True, color=C_HEADER_FG)
        c.fill = PatternFill("solid", fgColor=C_HEADER_BG)
    return ws


def main() -> None:
    wb = Workbook()
    build_data_sheet(wb)
    build_info_sheet(wb)
    BUILTIN_VLXP_TEMPLATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    wb.save(BUILTIN_VLXP_TEMPLATE_PATH)
    size = BUILTIN_VLXP_TEMPLATE_PATH.stat().st_size
    print(f"Đã ghi {BUILTIN_VLXP_TEMPLATE_PATH} ({size:,} byte)")


if __name__ == "__main__":
    main()
