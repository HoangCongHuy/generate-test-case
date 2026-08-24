"""chon nhieu bo ngu canh cho mot lan sinh

Revision ID: 0004_multi_ctx
Revises: 0003_models
Create Date: 2026-08-25

Một lần sinh có thể ghép nhiều bộ ngữ cảnh (ví dụ *VLXP chung* + *Phân hệ thi cử*).

Bảng nối thay vì cột mảng: cần khoá ngoại RESTRICT tới `context_preset_version` để phiên
bản đã dùng không bị xoá, và cần giữ **thứ tự ghép** vì thứ tự đổi thì prompt đổi.
Cột `generation.context_preset_version_id` giữ nguyên cho dữ liệu cũ đọc được.
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision: str = "0004_multi_ctx"
down_revision: str | None = "0003_models"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "generation_context",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("generation_id", sa.BigInteger(), nullable=False),
        sa.Column("context_preset_version_id", sa.BigInteger(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["generation_id"], ["generation.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["context_preset_version_id"],
            ["context_preset_version.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "generation_id", "context_preset_version_id", name="uq_gen_context_unique"
        ),
        sa.UniqueConstraint("generation_id", "seq", name="uq_gen_context_seq"),
    )
    op.create_index("ix_gen_context_generation", "generation_context", ["generation_id", "seq"])

    # Chuyển dữ liệu cũ sang bảng nối để mọi lần sinh đọc qua cùng một đường
    op.execute(
        "INSERT INTO generation_context (generation_id, context_preset_version_id, seq) "
        "SELECT id, context_preset_version_id, 1 FROM generation "
        "WHERE context_preset_version_id IS NOT NULL"
    )


def downgrade() -> None:
    op.drop_index("ix_gen_context_generation", table_name="generation_context")
    op.drop_table("generation_context")
