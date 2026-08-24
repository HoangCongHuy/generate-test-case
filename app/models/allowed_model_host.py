from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Identity,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin


class AllowedModelHost(Base, CreatedAtMixin):
    """Miền/dải IP mà hồ sơ mô hình được phép gọi tới (SRS FR-9.6, NFR-S9).

    Nguồn sự thật **lúc chạy**; biến môi trường `ALLOWED_MODEL_HOSTS` chỉ là hạt giống.
    """

    __tablename__ = "allowed_model_host"
    __table_args__ = (
        UniqueConstraint("pattern", name="uq_allowed_host_pattern"),
        CheckConstraint("kind IN ('domain','cidr')", name="ck_allowed_host_kind"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    pattern: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    created_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("user.id", ondelete="SET NULL")
    )
