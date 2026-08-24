from __future__ import annotations

from typing import Any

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
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JsonB, TimestampMixin


class ExcelTemplate(Base, TimestampMixin):
    """Mẫu xuất file (SRS FR-7). Đúng một bản `is_builtin` và một bản `is_default`."""

    __tablename__ = "excel_template"
    __table_args__ = (
        UniqueConstraint("name", name="uq_excel_template_name"),
        Index(
            "uq_excel_template_one_default",
            text("(true)"),
            unique=True,
            postgresql_where=text("is_default"),
        ),
        Index(
            "uq_excel_template_one_builtin",
            text("(true)"),
            unique=True,
            postgresql_where=text("is_builtin"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    sheet_name: Mapped[str | None] = mapped_column(String(200))
    header_row: Mapped[int | None] = mapped_column(Integer)
    column_alias_json: Mapped[dict[str, Any]] = mapped_column(JsonB, nullable=False, default=dict)
    unmapped_columns_json: Mapped[list[Any]] = mapped_column(JsonB, nullable=False, default=list)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    is_builtin: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    uploaded_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("user.id", ondelete="SET NULL")
    )
