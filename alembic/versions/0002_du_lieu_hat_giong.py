"""du lieu hat giong

Revision ID: 0002_seed
Revises: 72701e7087a8
Create Date: 2026-08-24

Nạp bằng migration để bản cài mới nào cũng dùng được ngay, không đợi ai bấm nút.
**Không** nạp tài khoản quản trị ở đây: mật khẩu mặc định trong migration là một lỗ hổng
đi theo mọi bản cài (SRS FR-1.7, DATABASE §8).
"""

from __future__ import annotations

from pathlib import Path

import sqlalchemy as sa

from alembic import op

revision: str = "0002_seed"
down_revision: str | None = "72701e7087a8"
branch_labels = None
depends_on = None

PROMPT_DIR = Path(__file__).resolve().parents[2] / "app" / "prompt"
BUILTIN_TEMPLATE = "app/export/templates/mau-testcase-mac-dinh.xlsx"

BUILTIN_PROFILES = [
    {
        "name": "Anthropic (Claude)",
        "builtin_code": "anthropic",
        "default_model": "claude-sonnet-4-5",
        "supports_vision": True,
        "supports_json_schema": True,
        "image_format": "anthropic_base64",
    },
    {
        "name": "OpenAI (GPT)",
        "builtin_code": "openai",
        "default_model": "gpt-4o",
        "supports_vision": True,
        "supports_json_schema": True,
        "image_format": "openai_image_url",
    },
    {
        "name": "Google (Gemini)",
        "builtin_code": "gemini",
        "default_model": "gemini-2.0-flash",
        "supports_vision": True,
        "supports_json_schema": True,
        "image_format": "gemini_inline_data",
    },
]


def _read(name: str) -> str:
    return (PROMPT_DIR / name).read_text(encoding="utf-8")


def upgrade() -> None:
    conn = op.get_bind()

    # --- Taxonomy (SRS FR-3.7) --------------------------------------------
    if not conn.execute(sa.text("SELECT 1 FROM taxonomy_version LIMIT 1")).first():
        conn.execute(
            sa.text(
                "INSERT INTO taxonomy_version (version_no, content_md, change_note, is_current) "
                "VALUES (1, :c, :n, true)"
            ),
            {"c": _read("taxonomy.md"), "n": "Bản cài sẵn theo SRS Phụ lục B"},
        )

    # --- Bộ ngữ cảnh VLXP (SRS FR-3.2) ------------------------------------
    exists = conn.execute(
        sa.text("SELECT id FROM context_preset WHERE name = :n"), {"n": "VLXP / VLMS"}
    ).first()
    if not exists:
        preset_id = conn.execute(
            sa.text(
                "INSERT INTO context_preset (name, description, is_active, is_seeded) "
                "VALUES (:n, :d, true, true) RETURNING id"
            ),
            {
                "n": "VLXP / VLMS",
                "d": "Tri thức nghiệp vụ hệ thống LMS của Viettel — phân miền, bẫy dữ liệu, TH1/TH2/TH3",
            },
        ).scalar_one()
        conn.execute(
            sa.text(
                "INSERT INTO context_preset_version "
                "(context_preset_id, version_no, content_md, change_note, is_current) "
                "VALUES (:p, 1, :c, :n, true)"
            ),
            {"p": preset_id, "c": _read("context_vlxp.md"), "n": "Bản cài sẵn theo SRS Phụ lục C"},
        )

    # --- Mẫu Excel mặc định (SRS FR-7.6) ----------------------------------
    if not conn.execute(sa.text("SELECT 1 FROM excel_template WHERE is_builtin")).first():
        conn.execute(
            sa.text(
                "INSERT INTO excel_template "
                "(name, file_path, sheet_name, header_row, column_alias_json, "
                " unmapped_columns_json, is_default, is_builtin) "
                "VALUES (:n, :p, 'Testcase', 5, '{}'::jsonb, '[]'::jsonb, true, true)"
            ),
            {"n": "Mẫu mặc định (cài sẵn)", "p": BUILTIN_TEMPLATE},
        )

    # --- Hồ sơ mô hình gắn sẵn (SRS FR-2.2) -------------------------------
    for profile in BUILTIN_PROFILES:
        found = conn.execute(
            sa.text("SELECT 1 FROM provider_profile WHERE name = :n"), {"n": profile["name"]}
        ).first()
        if found:
            continue
        conn.execute(
            sa.text(
                "INSERT INTO provider_profile "
                "(owner_user_id, name, kind, builtin_code, default_model, supports_vision, "
                " supports_json_schema, image_format, headers_json, is_seeded) "
                "VALUES (NULL, :n, 'builtin', :c, :m, :v, :j, :f, '[]'::jsonb, true)"
            ),
            {
                "n": profile["name"],
                "c": profile["builtin_code"],
                "m": profile["default_model"],
                "v": profile["supports_vision"],
                "j": profile["supports_json_schema"],
                "f": profile["image_format"],
            },
        )

    # --- Miền cho phép: hạt giống từ biến môi trường (SRS NFR-O2) ---------
    from app.config import get_settings

    for host in get_settings().seed_allowed_hosts:
        conn.execute(
            sa.text(
                "INSERT INTO allowed_model_host (pattern, kind, note, is_active) "
                "VALUES (:p, 'domain', :note, true) ON CONFLICT (pattern) DO NOTHING"
            ),
            {"p": host, "note": "Hạt giống từ ALLOWED_MODEL_HOSTS lần cài đầu"},
        )


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(sa.text("DELETE FROM allowed_model_host WHERE note LIKE 'Hạt giống%'"))
    conn.execute(sa.text("DELETE FROM provider_profile WHERE is_seeded"))
    conn.execute(sa.text("DELETE FROM excel_template WHERE is_builtin"))
    conn.execute(
        sa.text(
            "DELETE FROM context_preset_version WHERE context_preset_id IN "
            "(SELECT id FROM context_preset WHERE is_seeded)"
        )
    )
    conn.execute(sa.text("DELETE FROM context_preset WHERE is_seeded"))
    conn.execute(sa.text("DELETE FROM taxonomy_version"))
