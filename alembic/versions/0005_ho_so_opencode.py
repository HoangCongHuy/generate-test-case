"""ho so gan san cho gateway OpenCode Zen / Go

Revision ID: 0005_opencode
Revises: 0004_multi_ctx
Create Date: 2026-08-25

OpenCode Zen/Go là **gateway**: mỗi model giữ nguyên giao thức của nhà làm ra nó. Hai hồ sơ
`opencode_zen` / `opencode_go` chỉ nói được `/chat/completions`, nên `models_json` ở đây đã lọc
bỏ những họ model đi đường khác:

- `gpt-*`, `grok-*` → `/responses` (repo chưa có lớp nào nói giao thức này)
- `claude-*` → `/messages` → dùng hồ sơ `opencode_zen_claude` bên dưới
- `gemini-*` → điểm cuối riêng theo model
- `minimax-*`, `qwen*` → tài liệu OpenCode ghi `/messages`, chưa kiểm chứng được

Danh sách lấy từ `GET https://opencode.ai/zen/v1/models` và `.../zen/go/v1/models` ngày
2026-08-25. Đây là **dữ liệu**, không phải bảng tra cứu cố định (SRS RB-06): model mới ra thì
sửa trên UI-09, và `OpenAIProvider.list_models()` vẫn hợp nhất động lúc chạy.
"""

from __future__ import annotations

import json

import sqlalchemy as sa

from alembic import op

revision: str = "0005_opencode"
down_revision: str | None = "0004_multi_ctx"
branch_labels = None
depends_on = None

OPENCODE_HOST = "opencode.ai"

PROFILES = [
    {
        "name": "OpenCode Zen",
        "builtin_code": "opencode_zen",
        "default_model": "deepseek-v4-pro",
        "supports_vision": False,
        "supports_json_schema": True,
        "image_format": "none",
        "models": [
            "deepseek-v4-pro",
            "deepseek-v4-flash",
            "deepseek-v4-flash-free",
            "kimi-k3",
            "kimi-k2.7-code",
            "kimi-k2.6",
            "kimi-k2.5",
            "glm-5.2",
            "glm-5.1",
            "glm-5",
            "mimo-v2.5-free",
            "muse-spark-1.2",
            "muse-spark-1.2-contributor-free",
            "nemotron-3-ultra-free",
            "nemotron-3.5-lightning-free",
            "hy3-free",
        ],
    },
    {
        "name": "OpenCode Go",
        "builtin_code": "opencode_go",
        "default_model": "deepseek-v4-pro",
        "supports_vision": False,
        "supports_json_schema": True,
        "image_format": "none",
        "models": [
            "deepseek-v4-pro",
            "deepseek-v4-flash",
            "deepseek-v4-flash-vision-exp",
            "kimi-k3",
            "kimi-k2.7-code",
            "kimi-k2.6",
            "kimi-k2.5",
            "glm-5.3",
            "glm-5.2",
            "glm-5.1",
            "glm-5",
            "longcat-2.0",
            "mimo-v2.5-pro",
            "mimo-v2.5",
            "mimo-v2-pro",
            "muse-spark-1.2-contributor",
            "hy3",
            "hy3-preview",
            "ox-alpha-free",
        ],
    },
    {
        # Zen cho Claude qua giao thức Messages của Anthropic, nhưng xác thực Bearer —
        # `registry` dựng `AnthropicProvider(auth_style="bearer")` cho mã này.
        "name": "OpenCode Zen (Claude)",
        "builtin_code": "opencode_zen_claude",
        "default_model": "claude-sonnet-5",
        "supports_vision": True,
        "supports_json_schema": True,
        "image_format": "anthropic_base64",
        "models": [
            "claude-sonnet-5",
            "claude-opus-5",
            "claude-fable-5",
            "claude-haiku-4-5",
            "claude-opus-4-8",
            "claude-opus-4-7",
            "claude-opus-4-6",
            "claude-opus-4-5",
            "claude-sonnet-4-6",
            "claude-sonnet-4-5",
            "claude-sonnet-4",
        ],
    },
]


def upgrade() -> None:
    conn = op.get_bind()

    # Thiếu dòng này thì `url_guard.check_url` chặn thẳng, người dùng chỉ thấy "không nằm trong
    # danh sách miền được phép" mà không hiểu vì sao (SRS NFR-O2).
    conn.execute(
        sa.text(
            "INSERT INTO allowed_model_host (pattern, kind, note, is_active) "
            "VALUES (:p, 'domain', :n, true) ON CONFLICT (pattern) DO NOTHING"
        ),
        {"p": OPENCODE_HOST, "n": "Gateway OpenCode Zen / Go"},
    )

    for profile in PROFILES:
        found = conn.execute(
            sa.text("SELECT 1 FROM provider_profile WHERE name = :n"), {"n": profile["name"]}
        ).first()
        if found:
            continue
        conn.execute(
            sa.text(
                "INSERT INTO provider_profile "
                "(owner_user_id, name, kind, builtin_code, default_model, supports_vision, "
                " supports_json_schema, image_format, headers_json, models_json, is_seeded) "
                "VALUES (NULL, :n, 'builtin', :c, :m, :v, :j, :f, '[]'::jsonb, "
                " CAST(:mo AS jsonb), true)"
            ),
            {
                "n": profile["name"],
                "c": profile["builtin_code"],
                "m": profile["default_model"],
                "v": profile["supports_vision"],
                "j": profile["supports_json_schema"],
                "f": profile["image_format"],
                "mo": json.dumps(profile["models"]),
            },
        )


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(
        sa.text("DELETE FROM provider_profile WHERE builtin_code = ANY(:codes) AND is_seeded"),
        {"codes": [p["builtin_code"] for p in PROFILES]},
    )
    conn.execute(sa.text("DELETE FROM allowed_model_host WHERE pattern = :p"), {"p": OPENCODE_HOST})
