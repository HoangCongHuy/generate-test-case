"""chon nhom testcase can sinh

Revision ID: 0008_chon_nhom
Revises: 0007_lo_nhom
Create Date: 2026-08-25

Màn sinh testcase trước đây luôn xin đủ tám nhóm A–H. Người dùng nhiều khi chỉ cần vài
nhóm — chọn ít nhóm cũng là cách rẻ nhất để đầu ra một lượt không chạm trần `max_tokens`.

Lần sinh cũ điền sẵn cả tám nhóm: đó đúng là những gì đã xin lúc ấy, nên lịch sử không bị
đọc sai.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0008_chon_nhom"
down_revision: str | None = "0007_lo_nhom"
branch_labels = None
depends_on = None

TAT_CA_NHOM = '\'["A","B","C","D","E","F","G","H"]\''


def upgrade() -> None:
    op.add_column(
        "generation",
        sa.Column(
            "requested_groups",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text(TAT_CA_NHOM),
        ),
    )


def downgrade() -> None:
    op.drop_column("generation", "requested_groups")
