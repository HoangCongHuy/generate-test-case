"""Dependency dùng chung: phiên CSDL, người dùng hiện tại, quyền quản trị."""

from __future__ import annotations

import hashlib
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_sessionmaker
from app.models.user import User
from app.security.csrf import get_or_create_token

SESSION_USER_KEY = "user_id"


async def db_session() -> AsyncIterator[AsyncSession]:
    async with get_sessionmaker()() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


DbSession = Annotated[AsyncSession, Depends(db_session)]


class NotAuthenticated(HTTPException):
    def __init__(self) -> None:
        super().__init__(status.HTTP_401_UNAUTHORIZED, "Chưa đăng nhập")


async def current_user_optional(request: Request, session: DbSession) -> User | None:
    user_id = request.session.get(SESSION_USER_KEY)
    if not user_id:
        return None
    user = await session.get(User, int(user_id))
    if user is None or not user.is_active:
        request.session.clear()
        return None
    return user


async def current_user(
    user: Annotated[User | None, Depends(current_user_optional)],
) -> User:
    if user is None:
        raise NotAuthenticated()
    return user


CurrentUser = Annotated[User, Depends(current_user)]


async def admin_user(user: CurrentUser) -> User:
    """Quyền quản trị kiểm ở tầng server, không chỉ ẩn mục menu (SRS NFR-S8)."""
    if not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bạn không có quyền xem nội dung này.")
    return user


AdminUser = Annotated[User, Depends(admin_user)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def _static_fingerprint() -> str:
    """Dấu vân của thư mục tệp tĩnh — đổi khi bất kỳ tệp nào được sửa.

    Không dùng số phiên bản gói: nó chỉ đổi lúc phát hành, nên sửa CSS/JS lúc phát triển
    vẫn bị trình duyệt phục vụ từ cache — đúng cái bẫy đã làm bản vá JS không có tác dụng.
    Dựng lại image cũng làm mtime đổi, nên cách này đúng cho cả hai môi trường.
    """
    static_dir = Path(__file__).parent / "static"
    newest = 0.0
    for path in static_dir.rglob("*"):
        if path.is_file():
            newest = max(newest, path.stat().st_mtime)
    return hashlib.sha256(f"{newest}".encode()).hexdigest()[:10]


templates = Jinja2Templates(directory="app/templates")
STATIC_VERSION = _static_fingerprint()
templates.env.globals["static_version"] = STATIC_VERSION


def render(request: Request, name: str, context: dict | None = None, **kwargs):
    """Bọc `TemplateResponse` để mọi trang có sẵn user, csrf và cờ HTMX."""
    data = dict(context or {})
    data.setdefault("user", getattr(request.state, "user", None))
    # Trang lỗi có thể được kết xuất từ ngoài SessionMiddleware — không có phiên thì
    # vẫn phải hiện được trang, không được đổ thêm một lỗi nữa lên trên lỗi gốc.
    try:
        data["csrf_token"] = get_or_create_token(request)
    except AssertionError:
        data["csrf_token"] = ""
    data["is_htmx"] = request.headers.get("HX-Request") == "true"
    return templates.TemplateResponse(request, name, data, **kwargs)
