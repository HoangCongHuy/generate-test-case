"""danh sach model cho o chon

Revision ID: 0003_models
Revises: 0002_seed
Create Date: 2026-08-25

Ô chọn model thay cho ô nhập tự do ở nhà cung cấp gắn sẵn. Danh sách lấy động từ chính
nhà cung cấp; cột này là **dự phòng** khi máy chủ không ra được Internet, và là chỗ để
quản trị sửa mà không phải triển khai lại (SRS RB-06).
"""

from __future__ import annotations

import json

import sqlalchemy as sa

from alembic import op

revision: str = "0003_models"
down_revision: str | None = "0002_seed"
branch_labels = None
depends_on = None

# Giá trị hạt giống lần cài đầu. Danh sách model đổi liên tục — đây là dữ liệu sửa được
# trên màn Hồ sơ mô hình, không phải bảng tra cứu cố định trong mã nguồn.
SEED_MODELS = {
    "anthropic": [
        "claude-opus-5",
        "claude-sonnet-5",
        "claude-fable-5",
        "claude-haiku-4-5-20251001",
    ],
    "openai": ["gpt-4o", "gpt-4o-mini", "gpt-4.1", "o3", "o4-mini"],
    "gemini": ["gemini-2.5-pro", "gemini-2.5-flash", "gemini-2.0-flash"],
}


def upgrade() -> None:
    op.add_column(
        "provider_profile",
        sa.Column(
            "models_json",
            sa.dialects.postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    conn = op.get_bind()
    for code, models in SEED_MODELS.items():
        conn.execute(
            sa.text(
                "UPDATE provider_profile SET models_json = CAST(:m AS jsonb) "
                "WHERE builtin_code = :c AND models_json = '[]'::jsonb"
            ),
            {"m": json.dumps(models), "c": code},
        )
    # Model mặc định phải nằm trong danh sách, nếu không ô chọn hiện giá trị lạ
    conn.execute(
        sa.text(
            "UPDATE provider_profile SET default_model = models_json->>0 "
            "WHERE kind = 'builtin' AND jsonb_array_length(models_json) > 0 "
            "AND NOT (models_json ? default_model)"
        )
    )


def downgrade() -> None:
    op.drop_column("provider_profile", "models_json")
