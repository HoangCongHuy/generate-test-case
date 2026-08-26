"""UI-02, UI-03 — màn sinh và lưới sửa case (SRS FR-4, FR-5, FR-6, FR-7)."""

from __future__ import annotations

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from app.config import get_settings
from app.db import get_sessionmaker
from app.deps import CurrentUser, DbSession, render
from app.ingest.errors import IngestError
from app.ingest.router import read_all
from app.models.generation_case import GenerationCase
from app.prompt.builder import estimate_tokens
from app.providers.base import ImageBlock, LLMError
from app.schemas.case import GROUP_NAMES, REQUIRED_GROUPS
from app.security.csrf import verify_csrf
from app.services import (
    audit_service,
    case_service,
    context_service,
    credential_service,
    export_service,
    generation_service,
)
from app.services.generation_service import GenerationInput, GenerationRefused

router = APIRouter(tags=["generate"])

CASE_TYPES = [("normal", "Bình thường"), ("abnormal", "Bất thường"), ("boundary", "Biên")]
CASE_TYPE_LABELS = dict(CASE_TYPES)
PRIORITIES = ["Cao", "Trung bình", "Thấp"]
STYLE_PROFILE_OPTIONS = [("default", "Mặc định (12 cột chuẩn)"), ("vlxp", "VLXP")]


async def _new_context(session, user, **extra):
    credentials = await credential_service.list_for_user(session, user.id)
    chosen = next((c for c in credentials if c.is_default), credentials[0] if credentials else None)
    models = await credential_service.list_models(session, chosen) if chosen else []
    return {
        "user": user,
        "active": "generate",
        "credentials": credentials,
        "presets": await context_service.list_presets(session),
        "group_names": GROUP_NAMES,
        "required_groups": REQUIRED_GROUPS,
        "max_upload_mb": get_settings().max_upload_mb,
        "form": {},
        "models": models,
        "selected_model": _pick_model(chosen, models),
        "use_select": credential_service.uses_select(chosen.profile, models) if chosen else False,
        "style_profiles": STYLE_PROFILE_OPTIONS,
        **extra,
    }


def _pick_model(credential, models: list[str]) -> str:
    """Model đang chọn phải nằm trong danh sách, nếu không ô chọn hiện sai giá trị."""
    if credential is None:
        return ""
    for candidate in (credential.model, credential.profile.default_model):
        if candidate and candidate in models:
            return candidate
    return models[0] if models else (credential.model or "")


@router.get("/")
async def new_generation(request: Request, session: DbSession, user: CurrentUser):
    return render(request, "generate/new.html", await _new_context(session, user))


@router.get("/models")
async def models_fragment(
    request: Request, session: DbSession, user: CurrentUser, credential_id: int | None = None
):
    """FR-2.7 — lấy động nếu API hỗ trợ, luôn cho nhập tay."""
    credential = (
        await credential_service.get_owned(session, credential_id, user.id)
        if credential_id
        else None
    )
    models = await credential_service.list_models(session, credential) if credential else []
    return render(
        request,
        "partials/model_select.html",
        {
            "user": user,
            "models": models,
            "selected_model": _pick_model(credential, models),
            "use_select": (
                credential_service.uses_select(credential.profile, models) if credential else False
            ),
        },
    )


@router.post("/estimate-tokens")
async def estimate_fragment(request: Request, user: CurrentUser, document_text: str = Form("")):
    return render(
        request,
        "partials/token_estimate.html",
        {"user": user, "tokens": estimate_tokens(document_text) if document_text.strip() else 0},
    )


@router.post("/generations", dependencies=[Depends(verify_csrf)])
async def create_generation(
    request: Request,
    session: DbSession,
    user: CurrentUser,
    background: BackgroundTasks,
    screen_name: str = Form(...),
    ticket: str = Form(""),
    context_preset_ids: list[int] = Form(default=[]),
    groups: list[str] = Form(default=[]),
    credential_id: int = Form(...),
    model: str = Form(""),
    extra_note: str = Form(""),
    document_text: str = Form(""),
    style_profile: str = Form("default"),
    files: list[UploadFile] = File(default=[]),
):
    settings = get_settings()
    images: list[ImageBlock] = []
    read_result = None

    payloads: list[tuple[str, bytes]] = []
    total = 0
    for upload in files:
        if not upload.filename:
            continue
        content = await upload.read()
        total += len(content)
        if len(content) > settings.max_upload_mb * 1024 * 1024:
            size_mb = len(content) / 1024 / 1024
            message = (
                f"Tệp '{upload.filename}' nặng {size_mb:.1f} MB, "
                f"vượt giới hạn {settings.max_upload_mb} MB mỗi tệp."
            )
            context = await _new_context(session, user, error=message, form={"groups": groups})
            return render(request, "generate/new.html", context, status_code=400)
        payloads.append((upload.filename, content))

    if total > settings.max_generation_mb * 1024 * 1024:
        context = await _new_context(
            session,
            user,
            error=f"Tổng dung lượng đính kèm vượt {settings.max_generation_mb} MB.",
            form={"groups": groups},
        )
        return render(request, "generate/new.html", context, status_code=400)

    combined = document_text
    if payloads:
        try:
            read_result = read_all(payloads)
        except IngestError as exc:
            context = await _new_context(session, user, error=str(exc), form={"groups": groups})
            return render(request, "generate/new.html", context, status_code=400)
        images = read_result.images
        combined = "\n\n---\n\n".join(p for p in (document_text, read_result.text) if p.strip())

    try:
        generation = await generation_service.create(
            session,
            user,
            GenerationInput(
                screen_name=screen_name,
                ticket=ticket,
                context_preset_ids=context_preset_ids,
                groups=groups,
                credential_id=credential_id,
                model=model or None,
                extra_note=extra_note,
                document_text=combined,
                read_result=read_result,
                style_profile=style_profile,
            ),
        )
    except (GenerationRefused, ValueError) as exc:
        context = await _new_context(session, user, error=str(exc), form={"groups": groups})
        return render(request, "generate/new.html", context, status_code=400)

    await audit_service.record(
        session,
        user=user,
        action="generation.created",
        target_type="generation",
        target_id=generation.id,
        detail={"screen_name": generation.screen_name, "model": generation.model},
    )
    await session.commit()

    background.add_task(generation_service.run, get_sessionmaker(), generation.id, images)
    return RedirectResponse(f"/generations/{generation.id}", status_code=303)


async def _load_readable(session, generation_id: int, user):
    generation, can_edit = await generation_service.get_readable(session, generation_id, user.id)
    if generation is None:
        raise HTTPException(404, "Không tìm thấy lần sinh này.")
    return generation, can_edit


@router.get("/generations/{generation_id}")
async def show_generation(
    request: Request, session: DbSession, user: CurrentUser, generation_id: int
):
    generation, can_edit = await _load_readable(session, generation_id, user)
    contexts = await context_service.versions_for_generation(session, generation_id)
    return render(
        request,
        "generate/result.html",
        {
            "user": user,
            "active": "history",
            "generation": generation,
            "can_edit": can_edit,
            "contexts": contexts,
            "case_count": len(await case_service.list_cases(session, generation_id)),
        },
    )


@router.get("/generations/{generation_id}/status")
async def generation_status(
    request: Request, session: DbSession, user: CurrentUser, generation_id: int
):
    generation, can_edit = await _load_readable(session, generation_id, user)
    # Sinh theo lô nhóm ghi case xuống ngay từng lô — đếm để người dùng thấy nó đang chạy,
    # và để màn thất bại biết là vẫn còn case sinh được chứ không trắng tay
    case_count = len(await case_service.list_cases(session, generation_id))
    return render(
        request,
        "partials/generation_status.html",
        {
            "user": user,
            "generation": generation,
            "can_edit": can_edit,
            "case_count": case_count,
        },
    )


async def _grid_context(session, user, generation, can_edit):
    cases = await case_service.list_cases(session, generation.id)
    grouped: list[tuple[str, list[GenerationCase]]] = []
    for code in GROUP_NAMES:
        in_group = [c for c in cases if c.group_code == code]
        if in_group:
            grouped.append((code, in_group))
    return {
        "user": user,
        "generation": generation,
        "can_edit": can_edit,
        "cases": cases,
        "grouped": grouped,
        "group_names": GROUP_NAMES,
        "required_groups": REQUIRED_GROUPS,
        "missing": case_service.missing_required(cases, generation.requested_groups),
        "skipped": generation.skipped_groups or [],
        "case_types": CASE_TYPES,
        "case_type_labels": CASE_TYPE_LABELS,
        "priorities": PRIORITIES,
    }


@router.get("/generations/{generation_id}/grid")
async def grid_fragment(
    request: Request, session: DbSession, user: CurrentUser, generation_id: int
):
    generation, can_edit = await _load_readable(session, generation_id, user)
    context = await _grid_context(session, user, generation, can_edit)
    return render(request, "partials/case_grid.html", context)


@router.get("/generations/{generation_id}/coverage")
async def coverage_fragment(
    request: Request, session: DbSession, user: CurrentUser, generation_id: int
):
    generation, can_edit = await _load_readable(session, generation_id, user)
    context = await _grid_context(session, user, generation, can_edit)
    return render(request, "partials/coverage_warning.html", context)


# --- Sửa case -------------------------------------------------------------


async def _editable_case(session, case_id: int, user):
    case = await case_service.get_case(session, case_id)
    if case is None:
        raise HTTPException(404, "Không tìm thấy case.")
    generation, can_edit = await generation_service.get_readable(
        session, case.generation_id, user.id
    )
    if generation is None or not can_edit:
        raise HTTPException(403, "Bạn không có quyền sửa bộ testcase này.")
    return case, generation


@router.patch("/cases/{case_id}", dependencies=[Depends(verify_csrf)])
async def patch_case(request: Request, session: DbSession, user: CurrentUser, case_id: int):
    case, _ = await _editable_case(session, case_id, user)
    body = await request.json()
    try:
        await case_service.update_field(session, case, body.get("field", ""), body.get("value", ""))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True}


@router.patch("/cases/{case_id}/select", dependencies=[Depends(verify_csrf)])
async def patch_case_select(
    session: DbSession,
    user: CurrentUser,
    case_id: int,
    field: str = Form(...),
    value: str = Form(...),
):
    case, _ = await _editable_case(session, case_id, user)
    await case_service.update_field(session, case, field, value)
    return HTMLResponse("")


@router.post("/cases/{case_id}/duplicate", dependencies=[Depends(verify_csrf)])
async def duplicate_case(request: Request, session: DbSession, user: CurrentUser, case_id: int):
    case, generation = await _editable_case(session, case_id, user)
    await case_service.duplicate(session, case)
    context = await _grid_context(session, user, generation, True)
    return render(request, "partials/case_grid.html", context)


@router.delete("/cases/{case_id}", dependencies=[Depends(verify_csrf)])
async def delete_case(request: Request, session: DbSession, user: CurrentUser, case_id: int):
    case, generation = await _editable_case(session, case_id, user)
    await session.delete(case)
    await session.flush()
    await case_service.renumber(session, generation.id)
    context = await _grid_context(session, user, generation, True)
    return render(request, "partials/case_grid.html", context)


@router.post("/generations/{generation_id}/cases", dependencies=[Depends(verify_csrf)])
async def add_case(
    request: Request,
    session: DbSession,
    user: CurrentUser,
    generation_id: int,
    group: str = Form(...),
):
    generation, can_edit = await _load_readable(session, generation_id, user)
    if not can_edit:
        raise HTTPException(403, "Bạn không có quyền sửa bộ testcase này.")
    await case_service.add_blank(session, generation, group)
    context = await _grid_context(session, user, generation, True)
    return render(request, "partials/case_grid.html", context)


@router.post("/generations/{generation_id}/reorder", dependencies=[Depends(verify_csrf)])
async def reorder_cases(
    request: Request, session: DbSession, user: CurrentUser, generation_id: int
):
    generation, can_edit = await _load_readable(session, generation_id, user)
    if not can_edit:
        raise HTTPException(403, "Bạn không có quyền sửa bộ testcase này.")
    body = await request.json()
    await case_service.reorder(session, generation.id, [int(i) for i in body.get("ids", [])])
    return {"ok": True}


@router.post("/generations/{generation_id}/regenerate", dependencies=[Depends(verify_csrf)])
async def regenerate_group(
    request: Request,
    session: DbSession,
    user: CurrentUser,
    generation_id: int,
    group: str = Form(...),
):
    """FR-5.10 — sinh bổ sung một nhóm, giữ nguyên case đang có."""
    generation, can_edit = await _load_readable(session, generation_id, user)
    if not can_edit:
        raise HTTPException(403, "Bạn không có quyền sửa bộ testcase này.")
    await session.commit()

    try:
        await generation_service.regenerate_group(get_sessionmaker(), generation_id, group)
    except LLMError as exc:
        raise HTTPException(
            502, f"{exc.friendly} Chi tiết: {exc.raw[:500]}" if exc.raw else exc.friendly
        ) from exc

    refreshed, _ = await _load_readable(session, generation_id, user)
    context = await _grid_context(session, user, refreshed, True)
    return render(request, "partials/case_grid.html", context)


@router.post("/generations/{generation_id}/cancel", dependencies=[Depends(verify_csrf)])
async def cancel_generation(session: DbSession, user: CurrentUser, generation_id: int):
    generation, can_edit = await _load_readable(session, generation_id, user)
    if can_edit and generation.is_running:
        generation.status = "cancelled"
        await session.flush()
    return RedirectResponse(f"/generations/{generation_id}", status_code=303)


@router.delete("/generations/{generation_id}", dependencies=[Depends(verify_csrf)])
async def delete_generation(session: DbSession, user: CurrentUser, generation_id: int):
    generation, can_edit = await _load_readable(session, generation_id, user)
    if not can_edit:
        raise HTTPException(403, "Bạn không xoá được lần sinh của người khác.")
    await session.delete(generation)
    await audit_service.record(
        session,
        user=user,
        action="generation.deleted",
        target_type="generation",
        target_id=generation_id,
    )
    return HTMLResponse("")


# --- Xuất file ------------------------------------------------------------


@router.get("/generations/{generation_id}/export")
async def export_xlsx(session: DbSession, user: CurrentUser, generation_id: int):
    generation, _ = await _load_readable(session, generation_id, user)
    result = await export_service.build_xlsx(session, generation, author=user.full_name)
    await audit_service.record(
        session,
        user=user,
        action="export.built",
        target_type="generation",
        target_id=generation_id,
        detail={"unmapped_columns": result.unmapped_columns},
    )
    return Response(
        content=result.content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": result.content_disposition},
    )


@router.get("/generations/{generation_id}/export.md")
async def export_markdown(session: DbSession, user: CurrentUser, generation_id: int):
    generation, _ = await _load_readable(session, generation_id, user)
    result = await export_service.build_markdown(session, generation)
    return Response(
        content=result.content,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": result.content_disposition},
    )
