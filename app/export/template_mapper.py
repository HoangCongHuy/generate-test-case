"""Dò dòng tiêu đề và ánh xạ tên cột → chỉ số cột (SRS FR-7.3, FR-7.4)."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from openpyxl.worksheet.worksheet import Worksheet

from app.export.default_columns import COLUMNS, DEFAULT_ALIASES

MAX_HEADER_SCAN_ROWS = 30
MIN_MATCHES_TO_ACCEPT = 4


def normalize(text: str) -> str:
    """Bỏ dấu, bỏ khoảng trắng thừa, hạ chữ thường — để 'Tiền điều kiện' khớp 'TIEN DIEU KIEN'."""
    if text is None:
        return ""
    stripped = unicodedata.normalize("NFD", str(text))
    stripped = "".join(ch for ch in stripped if unicodedata.category(ch) != "Mn")
    stripped = stripped.replace("đ", "d").replace("Đ", "D")
    stripped = re.sub(r"[^a-zA-Z0-9]+", " ", stripped)
    return " ".join(stripped.lower().split())


@dataclass(slots=True)
class MappingResult:
    header_row: int
    column_index: dict[str, int] = field(default_factory=dict)  # khoá nội bộ → chỉ số cột (1-based)
    unmapped_titles: list[str] = field(default_factory=list)  # cột trong mẫu không hiểu được
    missing_keys: list[str] = field(default_factory=list)  # cột chuẩn mẫu không có

    @property
    def mapped_count(self) -> int:
        return len(self.column_index)


def _canonical_lookup(
    aliases: dict[str, str], columns: list[tuple[str, str]]
) -> dict[str, str]:
    """Chuẩn hoá → khoá nội bộ. Bí danh của quản trị đè lên bí danh mặc định."""
    lookup: dict[str, str] = {}
    for key, title in columns:
        lookup[normalize(title)] = key
    for alias, target in {**DEFAULT_ALIASES, **aliases}.items():
        target_key = next((k for k, t in columns if t == target), None)
        if target_key:
            lookup[normalize(alias)] = target_key
    return lookup


def detect(
    sheet: Worksheet,
    aliases: dict[str, str] | None = None,
    hint_row: int | None = None,
    columns: list[tuple[str, str]] | None = None,
) -> MappingResult:
    cols = columns or COLUMNS
    lookup = _canonical_lookup(aliases or {}, cols)
    rows_to_try = [hint_row] if hint_row else []
    rows_to_try += [r for r in range(1, MAX_HEADER_SCAN_ROWS + 1) if r != hint_row]

    best: MappingResult | None = None
    for row_idx in rows_to_try:
        if row_idx is None or row_idx > sheet.max_row:
            continue
        mapping: dict[str, int] = {}
        unmapped: list[str] = []
        for col_idx, cell in enumerate(sheet[row_idx], start=1):
            title = str(cell.value).strip() if cell.value is not None else ""
            if not title:
                continue
            key = lookup.get(normalize(title))
            if key and key not in mapping:
                mapping[key] = col_idx
            elif not key:
                unmapped.append(title)
        result = MappingResult(
            header_row=row_idx,
            column_index=mapping,
            unmapped_titles=unmapped,
            missing_keys=[k for k, _ in cols if k not in mapping],
        )
        if best is None or result.mapped_count > best.mapped_count:
            best = result
        if result.mapped_count >= len(cols):
            break

    if best is None or best.mapped_count < MIN_MATCHES_TO_ACCEPT:
        raise ValueError(
            "Không tìm thấy dòng tiêu đề trong mẫu Excel. "
            f"Đã quét {MAX_HEADER_SCAN_ROWS} dòng đầu và chỉ khớp được "
            f"{best.mapped_count if best else 0} cột. "
            "Kiểm tra lại mẫu, hoặc bổ sung bí danh cột ở màn quản trị."
        )
    return best
