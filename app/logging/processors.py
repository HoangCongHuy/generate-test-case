"""Bộ xử lý log: che bí mật và cắt trường dài (CODEBASE §7.1)."""

from __future__ import annotations

from typing import Any

from app.security.masking import mask_mapping


def mask_secrets(_logger: Any, _name: str, event_dict: dict) -> dict:
    """BẮT BUỘC đứng trước renderer — không có đường vòng nào ghi ra được key."""
    return mask_mapping(event_dict)


def make_truncator(max_chars: int):
    """Cắt mọi chuỗi quá dài.

    Không có nó thì chỉ một lần lỡ tay `log.info("prompt", prompt=prompt)` là toàn văn
    tài liệu nghiệp vụ nằm trong log (CODEBASE §7.2).
    """

    def truncate_long_values(_logger: Any, _name: str, event_dict: dict) -> dict:
        for key, value in list(event_dict.items()):
            if isinstance(value, str) and len(value) > max_chars:
                event_dict[key] = value[:max_chars] + f"…[cắt {len(value) - max_chars} ký tự]"
        return event_dict

    return truncate_long_values
