"""Ghi `CaseSet` vào workbook (SRS FR-7, Phụ lục D §E.6).

Bốn việc mẫu không tự làm được: thay biến tiêu đề, cắt dòng thừa, nới vùng khi bộ case dài
hơn vùng định dạng sẵn, và đổ trang *Thông tin chung*.
"""

from __future__ import annotations

import re
from copy import copy
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.cell_range import CellRange, MultiCellRange
from openpyxl.worksheet.worksheet import Worksheet

from app.export.default_columns import (
    BUILTIN_INFO_SHEET,
    CASE_TYPE_LABELS,
    DEFAULT_STATUS,
)
from app.export.template_mapper import MappingResult, detect
from app.schemas.case import GROUP_NAMES, CaseSet

VARIABLE_RE = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")


def _cell_value(case: Any, key: str, seq: int) -> Any:
    if key == "stt":
        return seq
    if key == "code":
        return case.code
    if key == "group":
        name = case.group_name or GROUP_NAMES.get(case.group, "")
        return f"{case.group} — {name}" if name else case.group
    if key == "title":
        return case.title
    if key == "precondition":
        return case.precondition
    if key == "steps":
        steps = list(case.steps or [])
        return "\n".join(f"{i}. {s}" for i, s in enumerate(steps, start=1))
    if key == "data":
        return case.data
    if key == "expected":
        return case.expected
    if key == "case_type":
        return CASE_TYPE_LABELS.get(case.case_type, case.case_type)
    if key == "priority":
        return case.priority
    if key == "status":
        return DEFAULT_STATUS
    return None  # "actual" — cố ý để trống, QA điền khi chạy


def _substitute_header(sheet: Worksheet, header_row: int, values: dict[str, str]) -> None:
    """Thay biến `{{...}}` ở khối tiêu đề (FR-7.13). Chỉ thay, không thực thi gì."""
    for row in sheet.iter_rows(min_row=1, max_row=max(header_row - 1, 1)):
        for cell in row:
            if isinstance(cell.value, str) and "{{" in cell.value:
                cell.value = VARIABLE_RE.sub(lambda m: values.get(m.group(1), ""), cell.value)


def _extend_styles(
    sheet: Worksheet, mapping: MappingResult, source_row: int, target_row: int
) -> None:
    """Chép định dạng dòng đầu vùng dữ liệu xuống dòng mới khi bộ case dài hơn vùng có sẵn."""
    for col_idx in mapping.column_index.values():
        source = sheet.cell(row=source_row, column=col_idx)
        target = sheet.cell(row=target_row, column=col_idx)
        target.font = copy(source.font)
        target.border = copy(source.border)
        target.alignment = copy(source.alignment)
        target.fill = copy(source.fill)


def _trim_leftovers(sheet: Worksheet, mapping: MappingResult, last_data_row: int) -> None:
    """Xoá dòng đã định dạng sẵn còn thừa sau case cuối, rồi thu các vùng về đúng dòng cuối.

    Không cắt thì file nộp cho khách có hàng trăm dòng kẻ khung rỗng.
    """
    if sheet.max_row > last_data_row:
        sheet.delete_rows(last_data_row + 1, sheet.max_row - last_data_row)

    last_col = max(mapping.column_index.values(), default=1)
    letter = get_column_letter(last_col)
    sheet.auto_filter.ref = f"A{mapping.header_row}:{letter}{last_data_row}"
    sheet.print_area = f"A1:{letter}{last_data_row}"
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


def _fill_info_sheet(sheet: Worksheet, case_set: CaseSet) -> None:
    """Đổ trang *Thông tin chung*: tiền điều kiện, bảng tra lỗi, nhóm bỏ qua."""
    sections: dict[str, list[list[Any]]] = {
        "general_preconditions": [
            [i, text, ""] for i, text in enumerate(case_set.general_preconditions, start=1)
        ],
        "error_messages": [
            [i, e.field, e.message, ""] for i, e in enumerate(case_set.error_messages, start=1)
        ],
        "skipped_groups": [
            [s.group, GROUP_NAMES.get(s.group, ""), s.reason, ""] for s in case_set.skipped_groups
        ],
    }
    for row in sheet.iter_rows():
        for cell in row:
            if not isinstance(cell.value, str):
                continue
            match = VARIABLE_RE.search(cell.value)
            if not match:
                continue
            key = match.group(1)
            cell.value = VARIABLE_RE.sub("", cell.value).strip()
            rows = sections.get(key)
            if not rows:
                continue
            start = cell.row + 2  # bỏ qua dòng tiêu đề bảng ngay dưới
            for offset, values in enumerate(rows):
                for col_offset, value in enumerate(values):
                    sheet.cell(row=start + offset, column=1 + col_offset, value=value)


def build_xlsx(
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

    mapping = detect(sheet, aliases or {}, hint_row=header_row)
    _substitute_header(
        sheet,
        mapping.header_row,
        {
            "screen_name": case_set.screen_name,
            "ticket": case_set.ticket or "",
            "author": author,
            "created_at": datetime.now().strftime("%d/%m/%Y"),
            "total_cases": str(len(case_set.cases)),
        },
    )

    first_data_row = mapping.header_row + 1
    style_source = first_data_row
    for offset, case in enumerate(case_set.cases):
        row_idx = first_data_row + offset
        if row_idx > sheet.max_row:
            _extend_styles(sheet, mapping, style_source, row_idx)
        for key, col_idx in mapping.column_index.items():
            sheet.cell(row=row_idx, column=col_idx, value=_cell_value(case, key, offset + 1))

    last_data_row = first_data_row + len(case_set.cases) - 1
    if case_set.cases:
        _trim_leftovers(sheet, mapping, last_data_row)

    if BUILTIN_INFO_SHEET in workbook.sheetnames:
        _fill_info_sheet(workbook[BUILTIN_INFO_SHEET], case_set)

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue(), mapping.unmapped_titles


def build_markdown(case_set: CaseSet) -> str:
    """Bản `.md` chi tiết kèm theo (SRS FR-7.9)."""
    lines = [f"# Testcase — {case_set.screen_name}"]
    if case_set.ticket:
        lines.append(f"\n**Ticket:** {case_set.ticket}")

    if case_set.general_preconditions:
        lines.append("\n## Tiền điều kiện chung\n")
        lines += [f"{i}. {t}" for i, t in enumerate(case_set.general_preconditions, start=1)]

    if case_set.error_messages:
        lines.append("\n## Bảng tra thông báo lỗi\n")
        lines.append("| Trường / ngữ cảnh | Thông báo lỗi |")
        lines.append("|---|---|")
        lines += [f"| {e.field} | {e.message} |" for e in case_set.error_messages]

    if case_set.skipped_groups:
        lines.append("\n## Nhóm không sinh case và lý do\n")
        lines.append("| Nhóm | Lý do |")
        lines.append("|---|---|")
        lines += [
            f"| {s.group} — {GROUP_NAMES.get(s.group, '')} | {s.reason} |"
            for s in case_set.skipped_groups
        ]

    current_group = None
    for case in case_set.cases:
        if case.group != current_group:
            current_group = case.group
            name = case.group_name or GROUP_NAMES.get(case.group, "")
            lines.append(f"\n## Nhóm {case.group} — {name}\n")
        lines.append(f"### {case.code} · {case.title}\n")
        lines.append(
            f"- **Độ ưu tiên:** {case.priority} · "
            f"**Loại:** {CASE_TYPE_LABELS.get(case.case_type, case.case_type)}"
        )
        lines.append(f"- **Tiền điều kiện:** {case.precondition or '—'}")
        lines.append("- **Các bước:**")
        lines += [f"  {i}. {s}" for i, s in enumerate(case.steps or [], start=1)]
        lines.append(f"- **Dữ liệu:** {case.data or '—'}")
        lines.append(f"- **Kết quả mong đợi:** {case.expected}")
    return "\n".join(lines) + "\n"
