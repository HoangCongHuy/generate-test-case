"""phong cach dau ra (style_profile)

Revision ID: 0009_phong_cach_dau_ra
Revises: 0008_chon_nhom
Create Date: 2026-08-27

Thêm cột `style_profile` cho mỗi lần sinh (DEV-TCGEN-003). Mặc định `'default'` giữ nguyên khuôn
12 cột chuẩn (SRS Phụ lục D); `'vlxp'` bật khuôn mẫu khách VLXP ở prompt/schema/export.

Lần sinh cũ điền `'default'`: đúng với khuôn duy nhất tồn tại lúc ấy, lịch sử không bị đọc sai.
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision: str = "0009_phong_cach_dau_ra"
down_revision: str | None = "0008_chon_nhom"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "generation",
        sa.Column(
            "style_profile",
            sa.String(length=16),
            nullable=False,
            server_default=sa.text("'default'"),
        ),
    )
    op.create_check_constraint(
        "ck_generation_style_profile",
        "generation",
        "style_profile IN ('default','vlxp')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_generation_style_profile", "generation", type_="check")
    op.drop_column("generation", "style_profile")
