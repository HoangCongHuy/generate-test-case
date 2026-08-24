"""Đăng nhập, khoá tạm, đổi mật khẩu (SRS FR-1)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.user import User
from app.security.password import hash_password, verify_password


@dataclass(slots=True)
class LoginResult:
    user: User | None
    error: str | None = None


async def find_by_username(session: AsyncSession, username: str) -> User | None:
    return await session.scalar(
        select(User).where(func.lower(User.username) == username.strip().lower())
    )


async def authenticate(session: AsyncSession, username: str, password: str) -> LoginResult:
    settings = get_settings()
    now = datetime.now(UTC)
    user = await find_by_username(session, username)

    # Thông báo giống nhau cho sai tên và sai mật khẩu — không tiết lộ tài khoản nào tồn tại
    generic = "Tên đăng nhập hoặc mật khẩu không đúng."

    if user is None:
        return LoginResult(None, generic)
    if not user.is_active:
        return LoginResult(None, "Tài khoản đã bị khoá. Liên hệ quản trị để mở lại.")
    if user.locked_until and user.locked_until > now:
        minutes = max(1, int((user.locked_until - now).total_seconds() // 60) + 1)
        return LoginResult(None, f"Đăng nhập sai nhiều lần. Thử lại sau {minutes} phút.")

    if not verify_password(password, user.password_hash):
        user.failed_login_count += 1
        if user.failed_login_count >= settings.max_failed_logins:
            user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
            user.failed_login_count = 0
        await session.flush()
        return LoginResult(None, generic)

    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now
    await session.flush()
    return LoginResult(user)


async def change_password(
    session: AsyncSession, user: User, new_password: str, *, clear_forced: bool = True
) -> None:
    user.password_hash = hash_password(new_password)
    user.password_changed_at = datetime.now(UTC)
    if clear_forced:
        user.must_change_password = False
    await session.flush()


async def create_user(
    session: AsyncSession,
    *,
    username: str,
    full_name: str,
    password: str,
    is_admin: bool = False,
    must_change_password: bool = True,
) -> User:
    user = User(
        username=username.strip().lower(),
        full_name=full_name.strip(),
        password_hash=hash_password(password),
        is_admin=is_admin,
        must_change_password=must_change_password,
    )
    session.add(user)
    await session.flush()
    return user
