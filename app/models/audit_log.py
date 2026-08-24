from __future__ import annotations

from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, Inet, JsonB


class AuditLog(Base, CreatedAtMixin):
    """Nhật ký thao tác (SRS FR-9.4). Chỉ thêm, không sửa.

    **Không** chứa nội dung tài liệu người dùng và **không** chứa API key.
    """

    __tablename__ = "audit_log"
    __table_args__ = (
        CheckConstraint("result IN ('success','failure')", name="ck_audit_result"),
        Index("ix_audit_created", text("created_at DESC")),
        Index("ix_audit_user_created", "user_id", text("created_at DESC")),
        Index("ix_audit_action_created", "action", text("created_at DESC")),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("user.id", ondelete="SET NULL")
    )
    username_snapshot: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    target_type: Mapped[str | None] = mapped_column(String(64))
    target_id: Mapped[str | None] = mapped_column(String(64))
    result: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'success'")
    )
    ip: Mapped[str | None] = mapped_column(Inet)
    request_id: Mapped[str | None] = mapped_column(String(64))
    detail: Mapped[dict[str, Any] | None] = mapped_column(JsonB)
