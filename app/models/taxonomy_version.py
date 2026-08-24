from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin


class TaxonomyVersion(Base, CreatedAtMixin):
    """Bộ luật liệt kê case A–H. Là **dữ liệu trong CSDL**, không phải file mã nguồn (FR-3.7)."""

    __tablename__ = "taxonomy_version"
    __table_args__ = (
        UniqueConstraint("version_no", name="uq_taxonomy_version_no"),
        Index(
            "uq_taxonomy_one_current",
            text("(true)"),
            unique=True,
            postgresql_where=text("is_current"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    content_md: Mapped[str] = mapped_column(Text, nullable=False)
    change_note: Mapped[str | None] = mapped_column(Text)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    created_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("user.id", ondelete="SET NULL")
    )
