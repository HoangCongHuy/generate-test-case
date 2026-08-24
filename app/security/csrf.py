"""Chống CSRF cho mọi thao tác ghi (SRS NFR-S5).

Mã thông báo nằm trong phiên và được đối chiếu với trường ẩn của biểu mẫu hoặc
header `X-CSRF-Token` do HTMX gửi lên.
"""

from __future__ import annotations

import secrets

from fastapi import HTTPException, Request, status

SESSION_KEY = "csrf_token"
FORM_FIELD = "csrf_token"
HEADER_NAME = "X-CSRF-Token"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def get_or_create_token(request: Request) -> str:
    token = request.session.get(SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        request.session[SESSION_KEY] = token
    return token


async def verify_csrf(request: Request) -> None:
    if request.method in SAFE_METHODS:
        return
    expected = request.session.get(SESSION_KEY)
    supplied = request.headers.get(HEADER_NAME)
    if not supplied:
        try:
            form = await request.form()
            supplied = str(form.get(FORM_FIELD) or "")
        except Exception:  # noqa: BLE001 - thân request không phải form
            supplied = ""
    if not expected or not supplied or not secrets.compare_digest(expected, supplied):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Phiên làm việc không hợp lệ. Tải lại trang rồi thử lại.",
        )
