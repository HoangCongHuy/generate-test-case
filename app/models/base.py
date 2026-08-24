"""Lớp nền cho ORM: kiểu dùng chung và mixin mốc thời gian."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, BigInteger, DateTime, Identity, String, func
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# JSONB trên PostgreSQL, JSON thường trên SQLite (chỉ dùng khi chạy kiểm thử).
JsonB = JSONB().with_variant(JSON(), "sqlite")
Inet = INET().with_variant(String(64), "sqlite")


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JsonB, list[Any]: JsonB}


def pk() -> Mapped[int]:
    return mapped_column(BigInteger, Identity(always=True), primary_key=True)


class TimestampMixin:
    """`created_at` cho mọi bảng; `updated_at` cho bảng sửa được (DATABASE §1)."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class CreatedAtMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
