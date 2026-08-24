"""Tài liệu dài: cắt theo tiêu đề rồi ghép (SRS FR-4.9).

Bản 1.0 cắt và **báo rõ cho người dùng là đã cắt** — không tóm tắt ngầm. Tóm tắt bằng
mô hình sẽ làm mất chính những chi tiết (tên trường, ràng buộc) mà việc sinh case cần nhất.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

HEADING_RE = re.compile(r"^#{1,6}\s+.+$", re.MULTILINE)


@dataclass(slots=True)
class ChunkResult:
    text: str
    was_truncated: bool
    dropped_chars: int


def fit(text: str, max_chars: int) -> ChunkResult:
    if len(text) <= max_chars:
        return ChunkResult(text=text, was_truncated=False, dropped_chars=0)

    positions = [m.start() for m in HEADING_RE.finditer(text)]
    cut_at = max_chars
    for pos in positions:
        if pos > max_chars:
            break
        cut_at = pos
    if cut_at < max_chars // 2:  # không có tiêu đề nào hợp lý → cắt thẳng
        cut_at = max_chars

    kept = text[:cut_at].rstrip()
    dropped = len(text) - len(kept)
    notice = (
        f"\n\n> **Ghi chú của hệ thống:** tài liệu quá dài nên đã bị cắt bớt "
        f"{dropped:,} ký tự ở phần cuối. Bộ testcase sinh ra có thể thiếu phần bị cắt."
    )
    return ChunkResult(text=kept + notice, was_truncated=True, dropped_chars=dropped)
