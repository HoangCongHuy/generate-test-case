from __future__ import annotations

from sqlalchemy import BigInteger, ForeignKey, Identity, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin


class GenerationShare(Base, CreatedAtMixin):
    """Chia sẻ chỉ đọc (SRS FR-8.6). Có dòng = xem được, không có dòng = không."""

    __tablename__ = "generation_share"
    __table_args__ = (
        UniqueConstraint("generation_id", "shared_with_user_id", name="uq_share_generation_user"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    generation_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("generation.id", ondelete="CASCADE"), nullable=False
    )
    shared_with_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    created_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("user.id", ondelete="SET NULL")
    )
