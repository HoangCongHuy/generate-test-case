"""UI-06, UI-07, UI-08, UI-10, UI-12, UI-13, UI-15 — màn quản trị (SRS FR-9)."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select

from app.config import get_settings
from app.deps import AdminUser, DbSession, render
from app.export.default_columns import COLUMN_TITLES
from app.models.allowed_model_host import AllowedModelHost
from app.models.audit_log import AuditLog
from app.models.context_preset import ContextPresetVersion
from app.models.excel_template import ExcelTemplate
from app.models.generation import Generation
from app.models.taxonomy_version import TaxonomyVersion
from app.models.user import User
from app.security.csrf import verify_csrf
from app.security.password import WeakPasswordError
from app.services import (
    audit_service,
    auth_service,
    context_service,
    export_service,
    host_service,
)

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(verify_csrf)])
WARN_ACTIONS = {"auth.login_failed", "url_guard.blocked"}


# --- UI-06 Người dùng ------------------------------------------------------


@router.get("/users")
async def users_page(request: Request, session: DbSession, user: AdminUser):
    users = list((await session.scalars(select(User).order_by(User.username))).all())
    return render(
        request,
        "admin/users.html",
        {
            "user": user,
            "active": "admin",
            "users": users,
            "temp_password": request.query_params.get("temp"),
            "temp_user": request.query_params.get("who"),
            "error": request.query_params.get("error"),
        },
    )


@router.post("/users")
async def create_user(
    session: DbSession,
    user: AdminUser,
    username: str = Form(...),
    full_name: str = Form(...),
    password: str = Form(...),
    is_admin: str = Form(""),
):
    existing = await auth_service.find_by_username(session, username)
    if existing is not None:
        return RedirectResponse("/admin/users?error=Tên đăng nhập đã tồn tại.", status_code=303)
    try:
        created = await auth_service.create_user(
            session,
            username=username,
            full_name=full_name,
            password=password,
            is_admin=bool(is_admin),
        )
    except WeakPasswordError as exc:
        return RedirectResponse(f"/admin/users?error={exc}", status_code=303)
    await audit_service.record(
        session, user=user, action="user.created", target_type="user", target_id=created.id
    )
    return RedirectResponse("/admin/users", status_code=303)


@router.post("/users/{user_id}/toggle")
async def toggle_user(session: DbSession, user: AdminUser, user_id: int):
    if user_id == user.id:
        return RedirectResponse(
            "/admin/users?error=Không tự khoá chính mình được.", status_code=303
        )
    target = await session.get(User, user_id)
    if target is not None:
        target.is_active = not target.is_active
        await audit_service.record(
            session,
            user=user,
            action="user.locked" if not target.is_active else "user.unlocked",
            target_type="user",
            target_id=user_id,
        )
    return RedirectResponse("/admin/users", status_code=303)


@router.post("/users/{user_id}/reset")
async def reset_password(session: DbSession, user: AdminUser, user_id: int):
    target = await session.get(User, user_id)
    if target is None:
        raise HTTPException(404, "Không tìm thấy tài khoản.")
    temp = secrets.token_urlsafe(9)
    await auth_service.change_password(session, target, temp, clear_forced=False)
    target.must_change_password = True  # FR-1.9
    await session.flush()
    await audit_service.record(
        session, user=user, action="user.password_reset", target_type="user", target_id=user_id
    )
    return RedirectResponse(f"/admin/users?temp={temp}&who={target.username}", status_code=303)


@router.post("/users/{user_id}/delete")
async def delete_user(session: DbSession, user: AdminUser, user_id: int):
    if user_id == user.id:
        return RedirectResponse("/admin/users?error=Không tự xoá chính mình được.", status_code=303)
    target = await session.get(User, user_id)
    if target is None:
        raise HTTPException(404, "Không tìm thấy tài khoản.")
    count = (
        await session.scalar(
            select(func.count()).select_from(Generation).where(Generation.user_id == user_id)
        )
    ) or 0
    if count:
        # DATABASE §5 — ON DELETE RESTRICT; nói thẳng thay vì để CSDL ném lỗi khó hiểu
        return RedirectResponse(
            f"/admin/users?error=Tài khoản này có {count} lần sinh nên không xoá được. "
            "Khoá tài khoản để chặn đăng nhập mà vẫn giữ lịch sử.",
            status_code=303,
        )
    await session.delete(target)
    await audit_service.record(
        session, user=user, action="user.deleted", target_type="user", target_id=user_id
    )
    return RedirectResponse("/admin/users", status_code=303)


# --- UI-07 Bộ ngữ cảnh -----------------------------------------------------


@router.get("/contexts")
async def contexts_page(
    request: Request, session: DbSession, user: AdminUser, preset_id: int | None = None
):
    presets = await context_service.list_presets(session, only_active=False)
    current = next((p for p in presets if p.id == preset_id), presets[0] if presets else None)
    versions = await context_service.list_versions(session, current.id) if current else []
    return render(
        request,
        "admin/markdown_editor.html",
        {
            "user": user,
            "active": "admin",
            "heading": "Quản trị — Bộ ngữ cảnh",
            "presets": presets,
            "current_preset": current,
            "versions": versions,
            "content_md": versions[0].content_md if versions else "",
            "restore_url": "/admin/contexts/restore",
            "create_url": "/admin/contexts/new",
            "saved": request.query_params.get("saved"),
            "error": request.query_params.get("error"),
        },
    )


@router.post("/contexts")
async def save_context(
    session: DbSession,
    user: AdminUser,
    preset_id: int = Form(...),
    content_md: str = Form(...),
    change_note: str = Form(""),
):
    version = await context_service.save_preset_version(
        session,
        preset_id=preset_id,
        content_md=content_md,
        change_note=change_note or None,
        user_id=user.id,
    )
    await audit_service.record(
        session,
        user=user,
        action="context.saved",
        target_type="context_preset",
        target_id=preset_id,
        detail={"version_no": version.version_no},
    )
    return RedirectResponse(
        f"/admin/contexts?preset_id={preset_id}&saved={version.version_no}", status_code=303
    )


@router.post("/contexts/new")
async def create_context(
    session: DbSession,
    user: AdminUser,
    name: str = Form(...),
    description: str = Form(""),
    content_md: str = Form(""),
):
    if not name.strip():
        return RedirectResponse(
            "/admin/contexts?error=" + quote("Tên bộ ngữ cảnh không được để trống."),
            status_code=303,
        )
    try:
        preset = await context_service.create_preset(
            session,
            name=name.strip(),
            description=description.strip() or None,
            content_md=content_md,
            user_id=user.id,
        )
    except ValueError as exc:
        return RedirectResponse("/admin/contexts?error=" + quote(str(exc)), status_code=303)
    await audit_service.record(
        session,
        user=user,
        action="context.created",
        target_type="context_preset",
        target_id=preset.id,
        detail={"name": preset.name},
    )
    return RedirectResponse(f"/admin/contexts?preset_id={preset.id}&saved=1", status_code=303)


@router.post("/contexts/restore")
async def restore_context(session: DbSession, user: AdminUser, version_id: int = Form(...)):
    source = await session.get(ContextPresetVersion, version_id)
    if source is None:
        raise HTTPException(404, "Không tìm thấy phiên bản.")
    version = await context_service.save_preset_version(
        session,
        preset_id=source.context_preset_id,
        content_md=source.content_md,
        change_note=f"Khôi phục từ phiên bản {source.version_no}",
        user_id=user.id,
    )
    return RedirectResponse(
        f"/admin/contexts?preset_id={source.context_preset_id}&saved={version.version_no}",
        status_code=303,
    )


# --- UI-12 Taxonomy --------------------------------------------------------


@router.get("/taxonomy")
async def taxonomy_page(request: Request, session: DbSession, user: AdminUser):
    versions = await context_service.list_taxonomy_versions(session)
    current = next((v for v in versions if v.is_current), versions[0] if versions else None)
    return render(
        request,
        "admin/markdown_editor.html",
        {
            "user": user,
            "active": "admin",
            "heading": "Quản trị — Taxonomy",
            "notice": (
                "Đây là bộ luật liệt kê case dùng cho MỌI lần sinh. Sửa sai ở đây làm hỏng chất "
                "lượng đầu ra của cả hệ thống. Mỗi lần lưu tạo một phiên bản mới, "
                "khôi phục lại được."
            ),
            "versions": versions,
            "content_md": current.content_md if current else "",
            "restore_url": "/admin/taxonomy/restore",
            "saved": request.query_params.get("saved"),
        },
    )


@router.post("/taxonomy")
async def save_taxonomy(
    session: DbSession, user: AdminUser, content_md: str = Form(...), change_note: str = Form("")
):
    version = await context_service.save_taxonomy_version(
        session, content_md=content_md, change_note=change_note or None, user_id=user.id
    )
    await audit_service.record(
        session,
        user=user,
        action="taxonomy.saved",
        target_type="taxonomy_version",
        target_id=version.id,
        detail={"version_no": version.version_no},
    )
    return RedirectResponse(f"/admin/taxonomy?saved={version.version_no}", status_code=303)


@router.post("/taxonomy/restore")
async def restore_taxonomy(session: DbSession, user: AdminUser, version_id: int = Form(...)):
    source = await session.get(TaxonomyVersion, version_id)
    if source is None:
        raise HTTPException(404, "Không tìm thấy phiên bản.")
    version = await context_service.save_taxonomy_version(
        session,
        content_md=source.content_md,
        change_note=f"Khôi phục từ phiên bản {source.version_no}",
        user_id=user.id,
    )
    return RedirectResponse(f"/admin/taxonomy?saved={version.version_no}", status_code=303)


# --- UI-08 Mẫu Excel -------------------------------------------------------


@router.get("/templates")
async def templates_page(request: Request, session: DbSession, user: AdminUser):
    return render(
        request,
        "admin/templates.html",
        {
            "user": user,
            "active": "admin",
            "templates": await export_service.list_templates(session),
            "standard_columns": COLUMN_TITLES,
            "error": request.query_params.get("error"),
        },
    )


@router.post("/templates")
async def upload_template(
    session: DbSession,
    user: AdminUser,
    name: str = Form(...),
    sheet_name: str = Form(""),
    file: UploadFile = File(...),
):
    if not (file.filename or "").lower().endswith(".xlsx"):
        return RedirectResponse("/admin/templates?error=Chỉ nhận tệp .xlsx.", status_code=303)
    settings = get_settings()
    content = await file.read()
    target = settings.template_dir / f"{datetime.now(UTC):%Y%m%d%H%M%S}-{file.filename}"
    target.write_bytes(content)

    template = ExcelTemplate(
        name=name.strip(),
        file_path=str(target),
        sheet_name=sheet_name.strip() or None,
        column_alias_json={},
        unmapped_columns_json=[],
        uploaded_by=user.id,
    )
    session.add(template)
    await session.flush()

    # Dò ngay dòng tiêu đề để báo kết quả ánh xạ (SRS FR-7.3, FR-7.4)
    try:
        from openpyxl import load_workbook

        from app.export.template_mapper import detect

        workbook = load_workbook(target)
        sheet = (
            workbook[template.sheet_name]
            if template.sheet_name and template.sheet_name in workbook.sheetnames
            else workbook.worksheets[0]
        )
        mapping = detect(sheet)
        template.header_row = mapping.header_row
        template.unmapped_columns_json = mapping.unmapped_titles
        await session.flush()
    except (ValueError, KeyError) as exc:
        await session.delete(template)
        target.unlink(missing_ok=True)
        return RedirectResponse(f"/admin/templates?error={exc}", status_code=303)

    await audit_service.record(
        session,
        user=user,
        action="template.uploaded",
        target_type="excel_template",
        target_id=template.id,
        detail={"unmapped_columns": template.unmapped_columns_json},
    )
    return RedirectResponse("/admin/templates", status_code=303)


@router.post("/templates/{template_id}/default")
async def set_default_template(session: DbSession, user: AdminUser, template_id: int):
    for existing in await export_service.list_templates(session):
        existing.is_default = existing.id == template_id
    await session.flush()
    await audit_service.record(
        session,
        user=user,
        action="template.set_default",
        target_type="excel_template",
        target_id=template_id,
    )
    return RedirectResponse("/admin/templates", status_code=303)


@router.post("/templates/{template_id}/alias")
async def add_alias(
    session: DbSession,
    user: AdminUser,
    template_id: int,
    alias: str = Form(...),
    target: str = Form(...),
):
    template = await session.get(ExcelTemplate, template_id)
    if template is None:
        raise HTTPException(404, "Không tìm thấy mẫu.")
    aliases = dict(template.column_alias_json or {})
    aliases[alias] = target
    template.column_alias_json = aliases
    template.unmapped_columns_json = [
        c for c in (template.unmapped_columns_json or []) if c != alias
    ]
    await session.flush()
    return RedirectResponse("/admin/templates", status_code=303)


@router.post("/templates/{template_id}/delete")
async def delete_template(session: DbSession, user: AdminUser, template_id: int):
    template = await session.get(ExcelTemplate, template_id)
    if template is None:
        raise HTTPException(404, "Không tìm thấy mẫu.")
    if template.is_builtin:
        return RedirectResponse(
            "/admin/templates?error=Không xoá được mẫu mặc định cài sẵn.", status_code=303
        )
    await session.delete(template)
    await audit_service.record(
        session,
        user=user,
        action="template.deleted",
        target_type="excel_template",
        target_id=template_id,
    )
    return RedirectResponse("/admin/templates", status_code=303)


# --- UI-10 Miền cho phép ---------------------------------------------------


@router.get("/hosts")
async def hosts_page(request: Request, session: DbSession, user: AdminUser):
    return render(
        request,
        "admin/hosts.html",
        {
            "user": user,
            "active": "admin",
            "hosts": await host_service.list_hosts(session),
            "error": request.query_params.get("error"),
        },
    )


@router.post("/hosts")
async def add_host(
    request: Request,
    session: DbSession,
    user: AdminUser,
    pattern: str = Form(...),
    note: str = Form(""),
    confirm: str = Form(""),
):
    cleaned = pattern.strip()
    kind = host_service.classify(cleaned)

    # Mẫu trỏ vào mạng nội bộ phải xác nhận hai bước (SRS RR-08)
    if host_service.is_risky(cleaned) and not confirm:
        return render(
            request,
            "admin/hosts.html",
            {
                "user": user,
                "active": "admin",
                "hosts": await host_service.list_hosts(session),
                "pending_risky": cleaned,
                "pending_note": note,
            },
        )

    session.add(
        AllowedModelHost(pattern=cleaned, kind=kind, note=note.strip() or None, created_by=user.id)
    )
    await session.flush()
    await audit_service.record(
        session, user=user, action="host.added", target_type="allowed_model_host", target_id=cleaned
    )
    return RedirectResponse("/admin/hosts", status_code=303)


@router.post("/hosts/{host_id}/toggle")
async def toggle_host(session: DbSession, user: AdminUser, host_id: int):
    host = await session.get(AllowedModelHost, host_id)
    if host is not None:
        host.is_active = not host.is_active
        await session.flush()
    return RedirectResponse("/admin/hosts", status_code=303)


@router.post("/hosts/{host_id}/delete")
async def delete_host(session: DbSession, user: AdminUser, host_id: int):
    host = await session.get(AllowedModelHost, host_id)
    if host is not None:
        await session.delete(host)
        await audit_service.record(
            session,
            user=user,
            action="host.deleted",
            target_type="allowed_model_host",
            target_id=host.pattern,
        )
    return RedirectResponse("/admin/hosts", status_code=303)


# --- UI-13 Nhật ký thao tác ------------------------------------------------


@router.get("/audit")
async def audit_page(
    request: Request,
    session: DbSession,
    user: AdminUser,
    action: str = "",
    only_failure: str = "",
):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(300)
    if action.strip():
        stmt = stmt.where(AuditLog.action.ilike(f"%{action.strip()}%"))
    if only_failure:
        stmt = stmt.where(AuditLog.result == "failure")
    entries = list((await session.scalars(stmt)).all())
    return render(
        request,
        "admin/audit.html",
        {
            "user": user,
            "active": "admin",
            "entries": entries,
            "action_filter": action,
            "only_failure": bool(only_failure),
            "warn_actions": WARN_ACTIONS,
            "retention_days": get_settings().audit_retention_days,
        },
    )


# --- UI-15 Thống kê --------------------------------------------------------


@router.get("/stats")
async def stats_page(request: Request, session: DbSession, user: AdminUser):
    rows = await session.execute(
        select(
            User.full_name,
            func.count(Generation.id),
            func.count(Generation.id).filter(Generation.status == "failed"),
        )
        .join(Generation, Generation.user_id == User.id)
        .group_by(User.full_name)
        .order_by(func.count(Generation.id).desc())
    )
    by_user = [{"name": r[0], "total": r[1], "failed": r[2]} for r in rows.all()]

    month = func.to_char(Generation.created_at, "YYYY-MM")
    rows = await session.execute(
        select(month, func.count(Generation.id), func.coalesce(func.sum(Generation.token_out), 0))
        .group_by(month)
        .order_by(month.desc())
        .limit(24)
    )
    by_month = [{"month": r[0], "total": r[1], "tokens": r[2]} for r in rows.all()]

    return render(
        request,
        "admin/stats.html",
        {"user": user, "active": "admin", "by_user": by_user, "by_month": by_month},
    )
