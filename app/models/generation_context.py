from __future__ import annotations

from sqlalchemy import BigInteger, ForeignKey, Identity, Index, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class GenerationContext(Base):
    """Bộ ngữ cảnh dùng cho một lần sinh (SRS FR-3.3).

    Bảng nối chứ không phải cột mảng: cần `ON DELETE RESTRICT` tới phiên bản ngữ cảnh để
    phiên bản đã dùng không bị xoá mất, và cần `seq` vì **thứ tự ghép đổi thì prompt đổi**.
    """

    __tablename__ = "generation_context"
    __table_args__ = (
        UniqueConstraint(
            "generation_id", "context_preset_version_id", name="uq_gen_context_unique"
        ),
        UniqueConstraint("generation_id", "seq", name="uq_gen_context_seq"),
        Index("ix_gen_context_generation", "generation_id", "seq"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    generation_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("generation.id", ondelete="CASCADE"), nullable=False
    )
    context_preset_version_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("context_preset_version.id", ondelete="RESTRICT"),
        nullable=False,
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
