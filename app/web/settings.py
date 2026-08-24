"""UI-05 — bộ kết nối và tài khoản của tôi (SRS FR-2, FR-1.4)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.deps import CurrentUser, DbSession, render
from app.security.csrf import verify_csrf
from app.security.password import WeakPasswordError, verify_password
from app.services import (
    audit_service,
    auth_service,
    credential_service,
    host_service,
    profile_service,
)

router = APIRouter(tags=["settings"])


async def _page_context(session, user, **extra):
    profiles = await profile_service.list_visible(session, user.id)
    first = profiles[0] if profiles else None
    models = credential_service.models_for_profile(first) if first else []
    return {
        "user": user,
        "active": "settings",
        "credentials": await credential_service.list_for_user(session, user.id),
        "profiles": profiles,
        "models": models,
        "selected_model": (first.default_model if first else "") or "",
        "use_select": credential_service.uses_select(first, models) if first else False,
        **extra,
    }


@router.get("/settings")
async def settings_page(request: Request, session: DbSession, user: CurrentUser):
    return render(request, "settings/index.html", await _page_context(session, user))


@router.get("/profile-models")
async def profile_models_fragment(
    request: Request, session: DbSession, user: CurrentUser, profile_id: int | None = None
):
    """Ô chọn model theo hồ sơ — dùng ở biểu mẫu thêm bộ kết nối (chưa có credential)."""
    profile = (
        await profile_service.get_visible(session, profile_id, user.id) if profile_id else None
    )
    models = credential_service.models_for_profile(profile) if profile else []
    return render(
        request,
        "partials/model_select.html",
        {
            "user": user,
            "models": models,
            "selected_model": (profile.default_model if profile else "") or "",
            "use_select": credential_service.uses_select(profile, models) if profile else False,
        },
    )


@router.post("/credentials", dependencies=[Depends(verify_csrf)])
async def create_credential(
    request: Request,
    session: DbSession,
    user: CurrentUser,
    label: str = Form(...),
    profile_id: int = Form(...),
    api_key: str = Form(""),
    base_url: str = Form(""),
    model: str = Form(""),
    is_default: str = Form(""),
):
    profile = await profile_service.get_visible(session, profile_id, user.id)
    if profile is None:
        context = await _page_context(
            session, user, error="Hồ sơ mô hình không tồn tại hoặc bạn không xem được."
        )
        return render(request, "settings/index.html", context, status_code=400)

    credential = await credential_service.create(
        session,
        user_id=user.id,
        profile_id=profile_id,
        label=label,
        api_key=api_key or None,
        base_url=base_url or None,
        model=model or None,
        is_default=bool(is_default),
    )
    await audit_service.record(
        session,
        user=user,
        action="credential.saved",
        target_type="api_credential",
        target_id=credential.id,
        detail={"profile_id": profile_id},  # không kèm key
    )
    return RedirectResponse("/settings", status_code=303)


@router.delete("/credentials/{credential_id}", dependencies=[Depends(verify_csrf)])
async def delete_credential(
    session: DbSession, user: CurrentUser, credential_id: int
) -> HTMLResponse:
    credential = await credential_service.get_owned(session, credential_id, user.id)
    if credential is not None:
        credential_service.invalidate_models_cache(credential_id)
        await session.delete(credential)
        await audit_service.record(
            session,
            user=user,
            action="credential.deleted",
            target_type="api_credential",
            target_id=credential_id,
        )
    return HTMLResponse("")


@router.post("/credentials/{credential_id}/test", dependencies=[Depends(verify_csrf)])
async def test_credential(
    request: Request, session: DbSession, user: CurrentUser, credential_id: int
):
    credential = await credential_service.get_owned(session, credential_id, user.id)
    if credential is None:
        return HTMLResponse(
            '<div class="alert alert-danger py-2 my-2 small">Không tìm thấy bộ kết nối.</div>',
            status_code=404,
        )
    rules = await host_service.rules(session)
    result = await credential_service.test_connection(session, credential, rules)
    return render(request, "partials/connection_test.html", {"user": user, "result": result})


@router.post("/settings/password", dependencies=[Depends(verify_csrf)])
async def change_own_password(
    request: Request,
    session: DbSession,
    user: CurrentUser,
    current_password: str = Form(...),
    password: str = Form(...),
    password_confirm: str = Form(...),
):
    error = None
    if not verify_password(current_password, user.password_hash):
        error = "Mật khẩu hiện tại không đúng."
    elif password != password_confirm:
        error = "Hai lần nhập mật khẩu mới không khớp."
    if error:
        context = await _page_context(session, user, password_error=error)
        return render(request, "settings/index.html", context, status_code=400)

    try:
        await auth_service.change_password(session, user, password)
    except WeakPasswordError as exc:
        context = await _page_context(session, user, password_error=str(exc))
        return render(request, "settings/index.html", context, status_code=400)

    await audit_service.record(session, user=user, action="auth.password_changed")
    return RedirectResponse("/settings", status_code=303)
