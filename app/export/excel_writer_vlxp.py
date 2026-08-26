"""Ghi `CaseSet` vào mẫu VLXP (DEV-TCGEN-003, profile 'vlxp').

Khác writer mặc định ở ba điểm cốt lõi của phong cách VLXP:
- Chèn **dòng section** theo cây `TestCase.section` (không mã, không lượt chạy).
- Cột mã dùng **công thức tự đánh số** `<prefix><n>`, bỏ qua dòng section (Kỳ vọng rỗng).
- Khối thống kê COUNTIF ở đầu sheet là công thức sống, writer chỉ thay biến tên/tiền tố.
"""

from __future__ import annotations

from copy import copy
from datetime import datetime
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.cell_range import CellRange, MultiCellRange
from openpyxl.worksheet.worksheet import Worksheet

from app.export.default_columns_vlxp import (
    BUILTIN_INFO_SHEET,
    COL_CODE,
    COL_EXPECTED,
    COL_PRECOND,
    COL_PURPOSE,
    COL_STEPS,
    EXPECTED_COL_LETTER,
    LAST_COL,
    PREFIX_CELL,
    VLXP_ALIASES,
    VLXP_COLUMNS,
)
from app.export.excel_writer import _fill_info_sheet, _substitute_header
from app.export.template_mapper import detect
from app.schemas.case import CaseSet, TestCase

C_SECTION_BG = "DDEBF7"
C_SECTION_FG = "1F4E79"


def _code_formula(header_row: int, first_data_row: int, row_idx: int) -> str:
    """Công thức mã case: rỗng ở dòng section (Kỳ vọng rỗng), ngược lại `<prefix><n>` tuần tự."""
    col, prefix = PREFIX_CELL[0], PREFIX_CELL  # 'B', 'B3'
    e = EXPECTED_COL_LETTER
    abs_prefix = f"${col}${prefix[1:]}"  # $B$3
    return (
        f'=IF(${e}{row_idx}="","",'
        f"{abs_prefix}&(ROW()-{header_row}-COUNTBLANK(${e}${first_data_row}:${e}{row_idx})))"
    )


def _style_data_cell(source_row: int, sheet: Worksheet, row_idx: int) -> None:
    """Chép định dạng dòng dữ liệu đầu tiên xuống dòng mới khi bộ case dài hơn vùng dựng sẵn."""
    for col_idx in range(1, LAST_COL + 1):
        src = sheet.cell(row=source_row, column=col_idx)
        dst = sheet.cell(row=row_idx, column=col_idx)
        dst.font = copy(src.font)
        dst.border = copy(src.border)
        dst.alignment = copy(src.alignment)
        dst.fill = copy(src.fill)


def _write_section_row(sheet: Worksheet, row_idx: int, label: str, depth: int) -> None:
    sheet.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=LAST_COL)
    cell = sheet.cell(row=row_idx, column=1, value=("    " * depth) + label)
    cell.font = Font(bold=True, color=C_SECTION_FG)
    cell.fill = PatternFill("solid", fgColor=C_SECTION_BG)
    cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=False)


def _write_case_row(
    sheet: Worksheet, row_idx: int, case: TestCase, header_row: int, first_data_row: int
) -> None:
    sheet.cell(
        row=row_idx, column=COL_CODE, value=_code_formula(header_row, first_data_row, row_idx)
    )
    sheet.cell(row=row_idx, column=COL_PURPOSE, value=case.title)
    sheet.cell(row=row_idx, column=COL_PRECOND, value=case.precondition)
    steps = list(case.steps or [])
    sheet.cell(
        row=row_idx,
        column=COL_STEPS,
        value="\n".join(f"{i}. {s}" for i, s in enumerate(steps, start=1)),
    )
    sheet.cell(row=row_idx, column=COL_EXPECTED, value=case.expected)


def _trim_leftovers(sheet: Worksheet, first_data_row: int, last_data_row: int) -> None:
    if sheet.max_row > last_data_row:
        sheet.delete_rows(last_data_row + 1, sheet.max_row - last_data_row)
    letter = get_column_letter(LAST_COL)
    end = max(last_data_row, first_data_row)
    sheet.print_area = f"A1:{letter}{end}"
    for validation in list(sheet.data_validations.dataValidation):
        trimmed = []
        for cell_range in list(validation.sqref.ranges):
            if cell_range.min_row > last_data_row:
                continue
            trimmed.append(
                CellRange(
                    min_col=cell_range.min_col,
                    min_row=cell_range.min_row,
                    max_col=cell_range.max_col,
                    max_row=min(cell_range.max_row, last_data_row),
                )
            )
        validation.sqref = MultiCellRange(trimmed)


def build_xlsx_vlxp(
    case_set: CaseSet,
    *,
    template_path: Path,
    sheet_name: str | None = None,
    header_row: int | None = None,
    aliases: dict[str, str] | None = None,
    author: str = "",
) -> tuple[bytes, list[str]]:
    """Trả về (nội dung file, danh sách cột trong mẫu không ánh xạ được)."""
    workbook = load_workbook(template_path)
    sheet = (
        workbook[sheet_name]
        if sheet_name and sheet_name in workbook.sheetnames
        else workbook.worksheets[0]
    )

    merged_aliases = {**VLXP_ALIASES, **(aliases or {})}
    mapping = detect(sheet, merged_aliases, hint_row=header_row, columns=VLXP_COLUMNS)
    hrow = mapping.header_row
    first_data_row = hrow + 1

    _substitute_header(
        sheet,
        hrow,
        {
            "screen_name": case_set.screen_name,
            "ticket": case_set.ticket or "",
            "author": author,
            "created_at": datetime.now().strftime("%d/%m/%Y"),
            "case_prefix": case_set.case_prefix or "TC-",
            "total_cases": str(len(case_set.cases)),
        },
    )

    row_idx = first_data_row
    prev_segments: list[str] = []
    for case in case_set.cases:
        segments = [s.strip() for s in (case.section or "").split(">") if s.strip()]
        common = 0
        while (
            common < len(segments)
            and common < len(prev_segments)
            and segments[common] == prev_segments[common]
        ):
            common += 1
        for depth in range(common, len(segments)):
            if row_idx > sheet.max_row:
                _style_data_cell(first_data_row, sheet, row_idx)
            _write_section_row(sheet, row_idx, segments[depth], depth)
            row_idx += 1
        prev_segments = segments

        if row_idx > sheet.max_row:
            _style_data_cell(first_data_row, sheet, row_idx)
        _write_case_row(sheet, row_idx, case, hrow, first_data_row)
        row_idx += 1

    last_data_row = row_idx - 1
    if case_set.cases:
        _trim_leftovers(sheet, first_data_row, last_data_row)

    if BUILTIN_INFO_SHEET in workbook.sheetnames:
        _fill_info_sheet(workbook[BUILTIN_INFO_SHEET], case_set)

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue(), mapping.unmapped_titles
