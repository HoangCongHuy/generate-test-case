"""Nhật ký thao tác — dữ liệu nghiệp vụ, khác log kỹ thuật (CODEBASE §7.5).

**Không** chứa nội dung tài liệu, **không** chứa key.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog
from app.models.user import User
from app.security.masking import mask_mapping


async def record(
    session: AsyncSession,
    *,
    user: User | None,
    action: str,
    result: str = "success",
    target_type: str | None = None,
    target_id: str | int | None = None,
    ip: str | None = None,
    request_id: str | None = None,
    detail: dict[str, Any] | None = None,
    username: str | None = None,
) -> None:
    entry = AuditLog(
        user_id=user.id if user else None,
        username_snapshot=(user.username if user else username) or "(ẩn danh)",
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        result=result,
        ip=ip,
        request_id=request_id,
        detail=mask_mapping(detail) if detail else None,
    )
    session.add(entry)
    await session.flush()
