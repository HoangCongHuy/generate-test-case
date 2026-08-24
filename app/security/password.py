"""Băm mật khẩu bằng bcrypt cost ≥ 12 (SRS NFR-S3)."""

from __future__ import annotations

from passlib.context import CryptContext

_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=12)

MIN_PASSWORD_LEN = 8


class WeakPasswordError(ValueError):
    pass


def hash_password(plain: str) -> str:
    if len(plain) < MIN_PASSWORD_LEN:
        raise WeakPasswordError(f"Mật khẩu phải dài ít nhất {MIN_PASSWORD_LEN} ký tự.")
    return _ctx.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _ctx.verify(plain, hashed)
    except ValueError:
        return False
