"""cay section + tien to ma vlxp

Revision ID: 0010_cay_section_vlxp
Revises: 0009_phong_cach_dau_ra
Create Date: 2026-08-27

Phong cách VLXP (DEV-TCGEN-003) mang thêm hai dữ kiện chảy qua trục CaseSet:

- `generation_case.section`: vị trí case trong cây UI component. Writer chèn dòng tiêu đề
  khi giá trị này đổi giữa hai case liền nhau. Mặc định '' — profile default không dùng.
- `generation.case_prefix`: tiền tố mã case (vd 'DMKH_') để `renumber` đánh số tuần tự.
  Mặc định 'TC-' giữ nguyên hành vi cũ.
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision: str = "0010_cay_section_vlxp"
down_revision: str | None = "0009_phong_cach_dau_ra"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "generation_case",
        sa.Column("section", sa.Text(), nullable=False, server_default=sa.text("''")),
    )
    op.add_column(
        "generation",
        sa.Column(
            "case_prefix",
            sa.String(length=32),
            nullable=False,
            server_default=sa.text("'TC-'"),
        ),
    )


def downgrade() -> None:
    op.drop_column("generation", "case_prefix")
    op.drop_column("generation_case", "section")
