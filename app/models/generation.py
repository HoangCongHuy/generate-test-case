from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JsonB, TimestampMixin

if TYPE_CHECKING:  # tham chiếu vòng: chỉ cần cho bộ kiểm kiểu
    from app.models.generation_case import GenerationCase

STATUSES = ("pending", "running", "done", "failed", "cancelled")
STYLE_PROFILES = ("default", "vlxp")


_TAT_CA_NHOM = text('\'["A","B","C","D","E","F","G","H"]\'')


class Generation(Base, TimestampMixin):
    """Một lần sinh testcase (SRS FR-5, FR-8)."""

    __tablename__ = "generation"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','running','done','failed','cancelled')",
            name="ck_generation_status",
        ),
        CheckConstraint(
            "style_profile IN ('default','vlxp')",
            name="ck_generation_style_profile",
        ),
        Index("ix_generation_user_created", "user_id", text("created_at DESC")),
        Index(
            "ix_generation_active",
            "status",
            postgresql_where=text("status IN ('pending','running')"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("user.id", ondelete="RESTRICT"), nullable=False
    )
    screen_name: Mapped[str] = mapped_column(String(500), nullable=False)
    ticket: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'pending'")
    )

    context_preset_version_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("context_preset_version.id", ondelete="RESTRICT")
    )
    taxonomy_version_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("taxonomy_version.id", ondelete="RESTRICT")
    )
    extra_note: Mapped[str | None] = mapped_column(Text)

    provider_profile_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("provider_profile.id", ondelete="SET NULL")
    )
    api_credential_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("api_credential.id", ondelete="SET NULL")
    )
    # Chụp lại hồ sơ lúc sinh — lịch sử không hỏng khi hồ sơ bị xoá (DATABASE §3.8)
    provider_snapshot: Mapped[dict[str, Any]] = mapped_column(JsonB, nullable=False, default=dict)
    model: Mapped[str] = mapped_column(String(200), nullable=False, server_default=text("''"))

    input_text: Mapped[str | None] = mapped_column(Text)
    input_chars: Mapped[int | None] = mapped_column(Integer)
    is_summarized: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )

    # Nhóm A–H người dùng chọn ở màn sinh (FR-5.12). Lần sinh cũ không có cột này nên
    # bản di trú điền sẵn cả tám nhóm — đúng với việc lúc đó luôn sinh hết.
    requested_groups: Mapped[list[Any]] = mapped_column(
        JsonB, nullable=False, server_default=_TAT_CA_NHOM
    )
    # Phong cách đầu ra (DEV-TCGEN-003). 'default' giữ khuôn 12 cột chuẩn; 'vlxp' theo mẫu khách
    # VLXP (dòng section, mã tự đánh số, kỳ vọng mirror bước). Rẽ nhánh ở prompt/schema/export.
    style_profile: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'default'")
    )
    case_prefix: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default=text("'TC-'"), default="TC-"
    )

    # Bốn cột dưới là chỗ ở của lược đồ CaseSet (SRS Phụ lục A)
    original_caseset_json: Mapped[dict[str, Any] | None] = mapped_column(JsonB)
    general_preconditions: Mapped[list[Any]] = mapped_column(JsonB, nullable=False, default=list)
    skipped_groups: Mapped[list[Any]] = mapped_column(JsonB, nullable=False, default=list)
    error_messages: Mapped[list[Any]] = mapped_column(JsonB, nullable=False, default=list)

    token_in: Mapped[int | None] = mapped_column(Integer)
    token_out: Mapped[int | None] = mapped_column(Integer)
    cost_estimate: Mapped[float | None] = mapped_column(Numeric(12, 4))
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    attempt_count: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default=text("1")
    )
    error_class: Mapped[str | None] = mapped_column(String(200))
    error_message: Mapped[str | None] = mapped_column(Text)

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    cases: Mapped[list[GenerationCase]] = relationship(
        back_populates="generation",
        cascade="all, delete-orphan",
        order_by="GenerationCase.seq",
    )

    @property
    def is_running(self) -> bool:
        return self.status in ("pending", "running")
