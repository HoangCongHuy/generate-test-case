"""Chế độ ép JSON dự phòng cho hồ sơ không hỗ trợ lược đồ (SRS FR-10.6).

Trích JSON từ phản hồi văn bản, kiểm tra theo `CaseSet`, sai thì thử lại **một lần** kèm
thông báo lỗi lược đồ.
"""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import ValidationError

from app.schemas.case import CaseSet

_FENCE_RE = re.compile(r"```(?:json)?\s*(.+?)```", re.DOTALL)


def extract_json(text: str) -> dict[str, Any]:
    """Lấy khối JSON đầu tiên trong một phản hồi văn bản.

    Chỉ dùng cho **chế độ dự phòng**. Nhà cung cấp có cơ chế ép JSON riêng thì phải dùng
    cơ chế đó, tuyệt đối không đi qua đây (CODEBASE §4.2).
    """
    candidate = text.strip()
    fenced = _FENCE_RE.search(candidate)
    if fenced:
        candidate = fenced.group(1).strip()

    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError:
        start, end = candidate.find("{"), candidate.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("Phản hồi không chứa khối JSON nào.") from None
        parsed = json.loads(candidate[start : end + 1])

    if not isinstance(parsed, dict):
        raise ValueError("Phản hồi là JSON nhưng không phải đối tượng.")
    return parsed


def validate_caseset(payload: dict[str, Any]) -> CaseSet:
    return CaseSet.model_validate(payload)


def describe_validation_error(exc: ValidationError) -> str:
    """Mô tả lỗi lược đồ đủ cụ thể để mô hình tự sửa ở lần thử lại."""
    lines = []
    for err in exc.errors()[:12]:
        loc = ".".join(str(p) for p in err["loc"])
        lines.append(f"- {loc}: {err['msg']}")
    return "\n".join(lines)


def json_only_reminder() -> str:
    """Nhắc lại khi phản hồi không có khối JSON nào — dùng cho lần thử thứ hai (FR-5.3)."""
    return (
        "Phản hồi trước không chứa đối tượng JSON nào. Hãy trả lại **chỉ** một đối tượng JSON "
        "hợp lệ đúng lược đồ đã nêu, bắt đầu bằng `{` và kết thúc bằng `}`, "
        "không kèm lời dẫn, không kèm giải thích."
    )


def retry_instruction(error_text: str) -> str:
    return (
        "Kết quả trước không đúng lược đồ JSON yêu cầu. Các lỗi cụ thể:\n"
        f"{error_text}\n\n"
        "Hãy trả lại **chỉ** một đối tượng JSON hợp lệ đúng lược đồ, không kèm giải thích, "
        "không kèm dấu ``` bao quanh."
    )
