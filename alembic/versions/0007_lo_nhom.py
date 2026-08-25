"""sinh testcase theo tung lo nhom

Revision ID: 0007_lo_nhom
Revises: 0006_max_tokens
Create Date: 2026-08-25

Nâng `max_tokens` lên 32000 vẫn `finish_reason=length`: model suy luận nghĩ bao nhiêu cũng
hết, vì một lượt xin đủ tám nhóm A–H là 4–6 nghìn token JSON đầu ra.

`groups_per_call` cắt lượt sinh thành nhiều lượt nhỏ. 0 giữ nguyên nếp cũ (một lượt cho cả
tám nhóm) — hồ sơ Anthropic/OpenAI/Gemini không việc gì phải trả tiền đầu vào tám lần khi
một lượt vẫn chạy tốt. Hai hồ sơ gateway OpenCode đặt 2 nhóm mỗi lượt: bốn lượt gọi, mỗi
lượt đầu ra chỉ còn khoảng một phần tư, đủ xa trần để phần nghĩ có chỗ thở.
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision: str = "0007_lo_nhom"
down_revision: str | None = "0006_max_tokens"
branch_labels = None
depends_on = None

GATEWAY_PROFILES = ("opencode_zen", "opencode_go")


def upgrade() -> None:
    op.add_column(
        "provider_profile",
        sa.Column("groups_per_call", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    op.execute(
        sa.text(
            "UPDATE provider_profile SET groups_per_call = 2 WHERE builtin_code = ANY(:codes)"
        ).bindparams(codes=list(GATEWAY_PROFILES))
    )


def downgrade() -> None:
    op.drop_column("provider_profile", "groups_per_call")
