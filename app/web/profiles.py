"""UI-09 — hồ sơ mô hình, gồm loại tuỳ chỉnh M3 (SRS FR-10)."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

from app.deps import CurrentUser, DbSession, render
from app.models.provider_profile import ProviderProfile
from app.security.csrf import verify_csrf
from app.services import audit_service, host_service, profile_service

router = APIRouter(tags=["profiles"])

KIND_LABELS = {
    "builtin": "M1 — gắn sẵn",
    "openai_compatible": "M2 — tương thích OpenAI",
    "custom": "M3 — tuỳ chỉnh",
}
KIND_CHOICES = [
    ("builtin", "M1 gắn sẵn", "Claude, GPT, Gemini, OpenCode Zen/Go"),
    ("openai_compatible", "M2 tương thích OpenAI", "Ollama, vLLM, LM Studio, gateway nội bộ"),
    ("custom", "M3 tuỳ chỉnh", "API nội bộ không theo chuẩn nào"),
]
BUILTIN_CHOICES = [
    ("anthropic", "Anthropic (Claude)"),
    ("openai", "OpenAI (GPT)"),
    ("gemini", "Google (Gemini)"),
    ("opencode_zen", "OpenCode Zen"),
    ("opencode_go", "OpenCode Go"),
    ("opencode_zen_claude", "OpenCode Zen (Claude)"),
]
AUTH_CHOICES = [
    ("bearer", "Bearer"),
    ("header", "Header tuỳ ý"),
    ("query", "Tham số truy vấn"),
    ("none", "Không có"),
]
IMAGE_CHOICES = [
    ("none", "Không hỗ trợ"),
    ("openai_image_url", "OpenAI image_url"),
    ("anthropic_base64", "Anthropic base64"),
    ("gemini_inline_data", "Gemini inline_data"),
]


def _form_context(user, profile: Any, **extra):
    return {
        "user": user,
        "active": "profiles",
        "profile": profile,
        "kind_choices": KIND_CHOICES,
        "builtin_choices": BUILTIN_CHOICES,
        "auth_choices": AUTH_CHOICES,
        "image_choices": IMAGE_CHOICES,
        "headers_text": json.dumps(
            getattr(profile, "headers_json", None) or [], ensure_ascii=False, indent=2
        ),
        "models_text": "\n".join(str(m) for m in (getattr(profile, "models_json", None) or [])),
        "payload_text": json.dumps(
            getattr(profile, "payload_template", None) or profile_service.DEFAULT_PAYLOAD_TEMPLATE,
            ensure_ascii=False,
            indent=2,
        ),
        **extra,
    }


class _Blank:
    """Hồ sơ rỗng cho biểu mẫu tạo mới — tránh rải `if profile` khắp template."""

    id = None
    name = ""
    kind = "custom"
    builtin_code = None
    endpoint_url = ""
    http_method = "POST"
    headers_json: list = []
    auth_mode = "bearer"
    auth_param_name = ""
    payload_template = None
    response_path = profile_service.DEFAULT_RESPONSE_PATH
    usage_path_json: dict = {}
    image_format = "none"
    supports_vision = False
    supports_json_schema = True
    default_model = ""
    models_json: list = []
    timeout_s = 120
    max_tokens = 16000
    groups_per_call = 0
    verify_tls = True
    owner_user_id = 1


@router.get("/profiles")
async def list_profiles(request: Request, session: DbSession, user: CurrentUser):
    profiles = await profile_service.list_visible(session, user.id)
    editable = {p.id for p in profiles if profile_service.can_edit(p, user.id, user.is_admin)}
    return render(
        request,
        "profiles/list.html",
        {
            "user": user,
            "active": "profiles",
            "profiles": profiles,
            "kind_labels": KIND_LABELS,
            "editable_ids": editable,
        },
    )


@router.get("/profiles/new")
async def new_profile(request: Request, user: CurrentUser):
    return render(request, "profiles/form.html", _form_context(user, _Blank()))


@router.get("/profiles/{profile_id}")
async def edit_profile(request: Request, session: DbSession, user: CurrentUser, profile_id: int):
    profile = await profile_service.get_visible(session, profile_id, user.id)
    if profile is None:
        raise HTTPException(404, "Không tìm thấy hồ sơ mô hình.")
    return render(request, "profiles/form.html", _form_context(user, profile))


def _parse_json_field(raw: str, fallback):
    if not raw.strip():
        return fallback
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON không hợp lệ: {exc.msg} (dòng {exc.lineno})") from exc


async def _save(session, user, profile: ProviderProfile | None, form: dict) -> ProviderProfile:
    target = profile or ProviderProfile()
    for field in (
        "name",
        "kind",
        "builtin_code",
        "endpoint_url",
        "http_method",
        "auth_mode",
        "auth_param_name",
        "response_path",
        "image_format",
        "default_model",
    ):
        setattr(target, field, form.get(field) or None)
    target.name = form["name"]
    target.headers_json = form["headers_json"]
    target.payload_template = form["payload_template"]
    target.usage_path_json = form["usage_path_json"]
    target.models_json = form["models_json"]
    target.supports_vision = form["supports_vision"]
    target.supports_json_schema = form["supports_json_schema"]
    target.timeout_s = form["timeout_s"]
    target.max_tokens = form["max_tokens"]
    target.groups_per_call = form["groups_per_call"]
    target.verify_tls = form["verify_tls"]
    target.http_method = form.get("http_method") or "POST"
    target.image_format = form.get("image_format") or "none"
    target.auth_mode = form.get("auth_mode") or "none"
    if profile is None:
        target.owner_user_id = None if form["shared"] else user.id
        target.created_by = user.id
        session.add(target)
    await session.flush()
    return target


@router.post("/profiles", dependencies=[Depends(verify_csrf)])
@router.post("/profiles/{profile_id}", dependencies=[Depends(verify_csrf)])
async def save_profile(
    request: Request,
    session: DbSession,
    user: CurrentUser,
    profile_id: int | None = None,
):
    raw = await request.form()
    profile = None
    if profile_id:
        profile = await profile_service.get_visible(session, profile_id, user.id)
        if profile is None or not profile_service.can_edit(profile, user.id, user.is_admin):
            raise HTTPException(403, "Bạn không sửa được hồ sơ này.")

    try:
        form = {
            "name": str(raw.get("name") or "").strip(),
            "kind": str(raw.get("kind") or "custom"),
            "builtin_code": str(raw.get("builtin_code") or "").strip() or None,
            "endpoint_url": str(raw.get("endpoint_url") or "").strip() or None,
            "http_method": str(raw.get("http_method") or "POST"),
            "auth_mode": str(raw.get("auth_mode") or "none"),
            "auth_param_name": str(raw.get("auth_param_name") or "").strip() or None,
            "response_path": str(raw.get("response_path") or "").strip() or None,
            "image_format": str(raw.get("image_format") or "none"),
            "default_model": (
                str(raw.get("default_model") or raw.get("default_model_free") or "").strip() or None
            ),
            "headers_json": _parse_json_field(str(raw.get("headers_json") or ""), []),
            "payload_template": _parse_json_field(str(raw.get("payload_template") or ""), None),
            "usage_path_json": {
                k: v
                for k, v in {
                    "token_in": str(raw.get("usage_token_in") or "").strip(),
                    "token_out": str(raw.get("usage_token_out") or "").strip(),
                }.items()
                if v
            },
            "supports_vision": bool(raw.get("supports_vision")),
            "supports_json_schema": bool(raw.get("supports_json_schema")),
            "timeout_s": int(raw.get("timeout_s") or 120),
            "max_tokens": int(raw.get("max_tokens") or 16000),
            "groups_per_call": int(raw.get("groups_per_call") or 0),
            "verify_tls": bool(raw.get("verify_tls")),
            "models_json": [
                line.strip()
                for line in str(raw.get("models_text") or "").splitlines()
                if line.strip()
            ],
            "shared": raw.get("scope") == "shared" and user.is_admin,
        }
    except ValueError as exc:
        blank = profile or _Blank()
        return render(
            request,
            "profiles/form.html",
            _form_context(user, blank, errors=[str(exc)]),
            status_code=400,
        )

    rules = await host_service.rules(session)
    errors = profile_service.validate(form, rules)
    if errors:
        blank = profile or _Blank()
        return render(
            request,
            "profiles/form.html",
            _form_context(user, blank, errors=errors),
            status_code=400,
        )

    saved = await _save(session, user, profile, form)
    await audit_service.record(
        session,
        user=user,
        action="profile.saved",
        target_type="provider_profile",
        target_id=saved.id,
        detail={"kind": saved.kind, "name": saved.name},
    )
    return RedirectResponse("/profiles", status_code=303)


@router.post("/profiles/{profile_id}/test", dependencies=[Depends(verify_csrf)])
async def test_profile(request: Request, session: DbSession, user: CurrentUser, profile_id: int):
    profile = await profile_service.get_visible(session, profile_id, user.id)
    if profile is None:
        raise HTTPException(404, "Không tìm thấy hồ sơ mô hình.")
    rules = await host_service.rules(session)
    result = await profile_service.test_profile(profile, rules)
    await audit_service.record(
        session,
        user=user,
        action="profile.health_check",
        target_type="provider_profile",
        target_id=profile_id,
        result="success" if result.ok else "failure",
        detail={"http_status": result.http_status, "duration_ms": result.duration_ms},
    )
    return render(request, "partials/connection_test.html", {"user": user, "result": result})


@router.get("/profiles/{profile_id}/duplicate")
async def duplicate_profile(
    request: Request, session: DbSession, user: CurrentUser, profile_id: int
):
    source = await profile_service.get_visible(session, profile_id, user.id)
    if source is None:
        raise HTTPException(404, "Không tìm thấy hồ sơ mô hình.")
    data = profile_service.export_json(source)
    data["name"] = f"{source.name} (bản sao)"
    clone = ProviderProfile(owner_user_id=user.id, created_by=user.id, **data)
    session.add(clone)
    await session.flush()
    return RedirectResponse(f"/profiles/{clone.id}", status_code=303)


@router.get("/profiles/{profile_id}/export")
async def export_profile(session: DbSession, user: CurrentUser, profile_id: int):
    """Xuất JSON để chia sẻ — **không kèm API key** (SRS FR-10.11)."""
    profile = await profile_service.get_visible(session, profile_id, user.id)
    if profile is None:
        raise HTTPException(404, "Không tìm thấy hồ sơ mô hình.")
    return JSONResponse(
        profile_service.export_json(profile),
        headers={"Content-Disposition": f'attachment; filename="ho-so-{profile.id}.json"'},
    )
