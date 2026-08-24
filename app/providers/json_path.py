"""Đọc giá trị theo đường dẫn JSON kiểu `$.choices[0].message.content` (FR-10.4).

Cố ý viết tay thay vì kéo thêm thư viện JSONPath: chỉ cần truy cập khoá và chỉ số,
mà một thư viện đầy đủ lại mở thêm bề mặt cho biểu thức do người dùng nhập.
"""

from __future__ import annotations

import re
from typing import Any

_TOKEN_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_\-]*)|\[(\d+)\]")


class JsonPathError(ValueError):
    pass


def extract(data: Any, path: str) -> Any:
    """Trả về giá trị tại `path`, hoặc ném `JsonPathError` kèm chỗ hỏng."""
    if not path:
        return data
    cleaned = path.strip()
    cleaned = cleaned.removeprefix("$")
    cleaned = cleaned.lstrip(".")

    current = data
    walked: list[str] = []
    for match in _TOKEN_RE.finditer(cleaned):
        key, index = match.group(1), match.group(2)
        if key is not None:
            walked.append(key)
            if not isinstance(current, dict) or key not in current:
                raise JsonPathError(
                    f"Không tìm thấy '{'.'.join(walked)}' trong phản hồi. "
                    f"Các khoá có ở mức này: {_keys_of(current)}"
                )
            current = current[key]
        else:
            idx = int(index)  # type: ignore[arg-type]
            walked.append(f"[{idx}]")
            if not isinstance(current, list) or idx >= len(current):
                detail = (
                    "không phải mảng"
                    if not isinstance(current, list)
                    else f"mảng chỉ có {len(current)} phần tử"
                )
                raise JsonPathError(f"Không lấy được phần tử {'.'.join(walked)}: {detail}")
            current = current[idx]
    return current


def _keys_of(value: Any) -> str:
    if isinstance(value, dict):
        return ", ".join(list(value)[:10]) or "(rỗng)"
    return f"(không phải đối tượng, là {type(value).__name__})"
