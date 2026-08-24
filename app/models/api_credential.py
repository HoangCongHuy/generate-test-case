from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin
from app.models.provider_profile import ProviderProfile


class ApiCredential(Base, TimestampMixin):
    """Bộ thông tin kết nối của từng người dùng (SRS FR-2)."""

    __tablename__ = "api_credential"
    __table_args__ = (
        UniqueConstraint("user_id", "label", name="uq_credential_user_label"),
        # Mỗi người tối đa một bộ mặc định — ép ở CSDL, không ép ở service (DATABASE §1.6)
        Index(
            "uq_credential_one_default",
            "user_id",
            unique=True,
            postgresql_where=text("is_default"),
            sqlite_where=text("is_default"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    provider_profile_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("provider_profile.id", ondelete="RESTRICT"), nullable=False
    )
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    base_url: Mapped[str | None] = mapped_column(Text)
    api_key_encrypted: Mapped[str | None] = mapped_column(Text)
    api_key_hint: Mapped[str | None] = mapped_column(String(16))
    model: Mapped[str | None] = mapped_column(String(200))
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    last_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_check_ok: Mapped[bool | None] = mapped_column(Boolean)
    last_check_message: Mapped[str | None] = mapped_column(Text)

    profile: Mapped[ProviderProfile] = relationship(lazy="joined")

    @property
    def masked_key(self) -> str:
        """API key chỉ ra ngoài ở dạng che (FR-2.4)."""
        if not self.api_key_encrypted:
            return "(không dùng key)"
        return f"…{self.api_key_hint}" if self.api_key_hint else "…"
