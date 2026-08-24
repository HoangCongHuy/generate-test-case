from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, TimestampMixin


class ContextPreset(Base, TimestampMixin):
    """Bộ ngữ cảnh dự án. Nội dung markdown nằm ở bảng phiên bản, không ở đây."""

    __tablename__ = "context_preset"
    __table_args__ = (UniqueConstraint("name", name="uq_context_preset_name"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    is_seeded: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    created_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("user.id", ondelete="SET NULL")
    )

    versions: Mapped[list[ContextPresetVersion]] = relationship(
        back_populates="preset", order_by="ContextPresetVersion.version_no.desc()"
    )


class ContextPresetVersion(Base, CreatedAtMixin):
    """Phiên bản bộ ngữ cảnh — **chỉ thêm, không sửa** (SRS FR-3.4)."""

    __tablename__ = "context_preset_version"
    __table_args__ = (
        UniqueConstraint("context_preset_id", "version_no", name="uq_cpv_preset_version"),
        Index(
            "uq_cpv_one_current",
            "context_preset_id",
            unique=True,
            postgresql_where=text("is_current"),
            sqlite_where=text("is_current"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    context_preset_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("context_preset.id", ondelete="RESTRICT"), nullable=False
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    content_md: Mapped[str] = mapped_column(Text, nullable=False)
    change_note: Mapped[str | None] = mapped_column(Text)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    created_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("user.id", ondelete="SET NULL")
    )

    preset: Mapped[ContextPreset] = relationship(back_populates="versions", lazy="joined")
