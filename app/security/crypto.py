"""Mã hoá API key bằng Fernet (SRS NFR-S1).

Chỉ module này được giải mã; và chỉ `providers/registry.py` được gọi hàm giải mã
(CODEBASE §6). Không có đường nào khác trong ứng dụng chạm tới key ở dạng rõ.
"""

from __future__ import annotations

from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings


class DecryptionError(RuntimeError):
    """Giải mã hỏng — thường là do ENCRYPTION_KEY đã đổi (ARCHITECTURE §11)."""


@lru_cache
def _fernet() -> Fernet:
    return Fernet(get_settings().encryption_key.encode())


def encrypt_api_key(plain: str) -> str:
    return _fernet().encrypt(plain.encode()).decode()


def decrypt_api_key(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise DecryptionError(
            "Không giải mã được API key. Khoá ENCRYPTION_KEY có thể đã thay đổi — "
            "người dùng cần nhập lại key."
        ) from exc


def key_hint(plain: str) -> str:
    """4 ký tự cuối để hiển thị dạng che. Cố ý không lưu độ dài hay tiền tố."""
    return plain[-4:] if len(plain) >= 4 else "…"
