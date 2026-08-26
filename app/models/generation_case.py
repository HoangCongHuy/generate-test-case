from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Identity,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JsonB, TimestampMixin

if TYPE_CHECKING:  # tham chiếu vòng: chỉ cần cho bộ kiểm kiểu
    from app.models.generation import Generation

GROUPS = ("A", "B", "C", "D", "E", "F", "G", "H")
CASE_TYPES = ("normal", "abnormal", "boundary")
PRIORITIES = ("Cao", "Trung bình", "Thấp")
REQUIRED_GROUPS = ("E", "F", "G")  # SRS FR-6.9


class GenerationCase(Base, TimestampMixin):
    """Một testcase trong lưới (SRS FR-6)."""

    __tablename__ = "generation_case"
    __table_args__ = (
        # Hoãn kiểm tra để đổi thứ tự bằng hoán vị trong một giao dịch (DATABASE §3.9)
        UniqueConstraint(
            "generation_id",
            "seq",
            name="uq_case_generation_seq",
            deferrable=True,
            initially="DEFERRED",
        ),
        UniqueConstraint(
            "generation_id",
            "case_code",
            name="uq_case_generation_code",
            deferrable=True,
            initially="DEFERRED",
        ),
        CheckConstraint("group_code IN ('A','B','C','D','E','F','G','H')", name="ck_case_group"),
        CheckConstraint("case_type IN ('normal','abnormal','boundary')", name="ck_case_type"),
        CheckConstraint("priority IN ('Cao','Trung bình','Thấp')", name="ck_case_priority"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    generation_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("generation.id", ondelete="CASCADE"), nullable=False
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    case_code: Mapped[str] = mapped_column(String(32), nullable=False)
    group_code: Mapped[str] = mapped_column(String(1), nullable=False)
    group_name: Mapped[str] = mapped_column(String(200), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    precondition: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("''"))
    steps: Mapped[list[Any]] = mapped_column(JsonB, nullable=False, default=list)
    data: Mapped[str | None] = mapped_column(Text)
    expected: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("''"))
    case_type: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'normal'")
    )
    priority: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'Trung bình'")
    )
    # Vị trí trong cây UI (phong cách VLXP). Writer chèn dòng tiêu đề
    # khi giá trị này đổi giữa hai case liền nhau (DEV-TCGEN-003).
    section: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("''"), default=""
    )
    is_edited: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    is_user_added: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )

    generation: Mapped[Generation] = relationship(back_populates="cases")
