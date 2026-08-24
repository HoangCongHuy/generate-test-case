"""UI-01, UI-11 — đăng nhập, đăng xuất, đổi mật khẩu bắt buộc (SRS FR-1)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from app.deps import CurrentUser, DbSession, render
from app.security.csrf import verify_csrf
from app.security.password import WeakPasswordError
from app.services import audit_service, auth_service

router = APIRouter(tags=["auth"])


@router.get("/login")
async def login_form(request: Request):
    if request.session.get("user_id"):
        return RedirectResponse("/", status_code=303)
    return render(request, "auth/login.html", {"user": None})


@router.post("/login", dependencies=[Depends(verify_csrf)])
async def login(
    request: Request,
    session: DbSession,
    username: str = Form(...),
    password: str = Form(...),
):
    result = await auth_service.authenticate(session, username, password)
    if result.user is None:
        await audit_service.record(
            session,
            user=None,
            username=username.strip().lower(),
            action="auth.login_failed",
            result="failure",
            ip=request.client.host if request.client else None,
            request_id=getattr(request.state, "request_id", None),
        )
        return render(
            request,
            "auth/login.html",
            {"user": None, "error": result.error, "username": username},
            status_code=401,
        )

    request.session["user_id"] = result.user.id
    await audit_service.record(
        session,
        user=result.user,
        action="auth.login",
        ip=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    target = "/password/change" if result.user.must_change_password else "/"
    return RedirectResponse(target, status_code=303)


@router.post("/logout", dependencies=[Depends(verify_csrf)])
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


@router.get("/password/change")
async def password_change_form(request: Request, user: CurrentUser):
    return render(request, "auth/password_change.html", {"user": user})


@router.post("/password/change", dependencies=[Depends(verify_csrf)])
async def password_change(
    request: Request,
    session: DbSession,
    user: CurrentUser,
    password: str = Form(...),
    password_confirm: str = Form(...),
):
    if password != password_confirm:
        return render(
            request,
            "auth/password_change.html",
            {"user": user, "error": "Hai lần nhập mật khẩu không khớp."},
            status_code=400,
        )
    try:
        await auth_service.change_password(session, user, password)
    except WeakPasswordError as exc:
        return render(
            request, "auth/password_change.html", {"user": user, "error": str(exc)}, status_code=400
        )
    await audit_service.record(session, user=user, action="auth.password_changed")
    return RedirectResponse("/", status_code=303)
