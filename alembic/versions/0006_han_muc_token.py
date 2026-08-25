"""han muc token rieng cho tung ho so

Revision ID: 0006_max_tokens
Revises: 0005_opencode
Create Date: 2026-08-25

`max_tokens` trước đây là hằng 16000 trong `GenerateRequest`. Với model suy luận thì phần
nghĩ cũng tiêu vào hạn mức đó: `deepseek-v4-flash` qua OpenCode Go nghĩ hết 16000 token rồi
trả `content` rỗng kèm `finish_reason=length`, không viết được chữ nào của kết quả.

Trần mỗi nhà cung cấp một khác (gpt-4o 16384, Claude 64000), nên đây phải là thiết lập theo
hồ sơ chứ không phải một con số dùng chung. Hai hồ sơ OpenCode được nâng sẵn lên 32000 vì
model ở đó phần lớn là model suy luận; các hồ sơ khác giữ 16000 như cũ.
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision: str = "0006_max_tokens"
down_revision: str | None = "0005_opencode"
branch_labels = None
depends_on = None

REASONING_PROFILES = ("opencode_zen", "opencode_go")


def upgrade() -> None:
    op.add_column(
        "provider_profile",
        sa.Column("max_tokens", sa.Integer(), nullable=False, server_default=sa.text("16000")),
    )
    # Nâng hạn mức mà giữ nguyên 120 giây chờ thì chỉ đổi lỗi `finish_reason=length` lấy lỗi
    # `ReadTimeout`: nghĩ 32000 token qua gateway lâu hơn hai phút là chuyện thường.
    op.execute(
        sa.text(
            "UPDATE provider_profile SET max_tokens = 32000, "
            "timeout_s = CASE WHEN timeout_s = 120 THEN 300 ELSE timeout_s END "
            "WHERE builtin_code = ANY(:codes)"
        ).bindparams(codes=list(REASONING_PROFILES))
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE provider_profile SET timeout_s = 120 "
            "WHERE builtin_code = ANY(:codes) AND timeout_s = 300"
        ).bindparams(codes=list(REASONING_PROFILES))
    )
    op.drop_column("provider_profile", "max_tokens")
