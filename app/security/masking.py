"""Che bí mật trước khi ghi log hoặc hiển thị (SRS NFR-S2, NFR-S10).

Bộ che phải chạy **trước** renderer của structlog để không có đường vòng nào ghi ra
được key (CODEBASE §7.1).
"""

from __future__ import annotations

import re

# Các dạng key thường gặp + chuỗi dài kiểu token
_KEY_PATTERNS = [
    re.compile(r"\b(sk-[A-Za-z0-9_\-]{8,})"),
    re.compile(r"\b(sk-ant-[A-Za-z0-9_\-]{8,})"),
    re.compile(r"\b(AIza[A-Za-z0-9_\-]{20,})"),
    re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,})"),
    re.compile(r"\b(eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,})"),
]
_BEARER = re.compile(r"(?i)\b(bearer\s+)([A-Za-z0-9._\-]{8,})")

SENSITIVE_FIELD_NAMES = {
    "api_key",
    "api_key_encrypted",
    "apikey",
    "authorization",
    "password",
    "password_hash",
    "secret",
    "secret_key",
    "encryption_key",
    "token",
    "x-api-key",
}


def mask_value(value: str) -> str:
    """Giữ lại 4 ký tự cuối để còn đối chiếu, bỏ phần còn lại."""
    if len(value) <= 4:
        return "…"
    return f"…{value[-4:]}"


def mask_text(text: str) -> str:
    """Quét một chuỗi tự do và che mọi thứ trông giống bí mật."""
    out = text
    for pattern in _KEY_PATTERNS:
        out = pattern.sub(lambda m: mask_value(m.group(1)), out)
    out = _BEARER.sub(lambda m: m.group(1) + mask_value(m.group(2)), out)
    return out


def mask_mapping(data: dict, max_depth: int = 6) -> dict:
    """Che theo **tên trường** trước, rồi quét nội dung chuỗi."""
    if max_depth <= 0:
        return data
    out: dict = {}
    for key, value in data.items():
        lowered = str(key).lower()
        if lowered in SENSITIVE_FIELD_NAMES:
            out[key] = mask_value(str(value)) if value else value
        elif isinstance(value, dict):
            out[key] = mask_mapping(value, max_depth - 1)
        elif isinstance(value, list):
            out[key] = [
                mask_mapping(v, max_depth - 1)
                if isinstance(v, dict)
                else (mask_text(v) if isinstance(v, str) else v)
                for v in value
            ]
        elif isinstance(value, str):
            out[key] = mask_text(value)
        else:
            out[key] = value
    return out
