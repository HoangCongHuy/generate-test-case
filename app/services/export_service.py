"""Điều phối xuất Excel (SRS FR-7).

Xuất từ **bản đang hiển thị trên lưới**, không phải bản gốc mô hình sinh ra (FR-7.1).
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import quote

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.export import excel_writer, excel_writer_vlxp
from app.export.default_columns import BUILTIN_TEMPLATE_PATH
from app.export.default_columns_vlxp import (
    BUILTIN_VLXP_SHEET_NAME,
    BUILTIN_VLXP_TEMPLATE_PATH,
)
from app.export.default_columns_vlxp import HEADER_ROW as VLXP_HEADER_ROW
from app.models.excel_template import ExcelTemplate
from app.models.generation import Generation
from app.services import case_service

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(slots=True)
class ExportResult:
    filename: str
    content: bytes
    unmapped_columns: list[str]

    @property
    def content_disposition(self) -> str:
        """Header HTTP chỉ nhận latin-1, mà tên màn hình thì có dấu tiếng Việt.

        RFC 5987: gửi kèm bản bỏ dấu làm dự phòng cho trình duyệt cũ, và bản UTF-8
        đã mã hoá phần trăm cho trình duyệt hiện hành.
        """
        ascii_name = (
            unicodedata.normalize("NFKD", self.filename).encode("ascii", "ignore").decode("ascii")
        ) or "testcase.xlsx"
        encoded = quote(self.filename, safe="")
        return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{encoded}"


async def default_template(session: AsyncSession) -> ExcelTemplate | None:
    return await session.scalar(select(ExcelTemplate).where(ExcelTemplate.is_default))


async def list_templates(session: AsyncSession) -> list[ExcelTemplate]:
    return list(
        (
            await session.scalars(
                select(ExcelTemplate).order_by(ExcelTemplate.is_default.desc(), ExcelTemplate.name)
            )
        ).all()
    )


def resolve_path(template: ExcelTemplate | None) -> Path:
    """Mẫu cài sẵn đi theo image; mẫu công ty nằm ở TEMPLATE_DIR."""
    if template is None:
        return BUILTIN_TEMPLATE_PATH
    raw = Path(template.file_path)
    if raw.is_absolute():
        return raw
    candidate = PROJECT_ROOT / raw
    if candidate.exists():
        return candidate
    return get_settings().template_dir / raw.name


def build_filename(generation: Generation, suffix: str = "xlsx") -> str:
    """SRS FR-7.8 — `Testcase_<màn hình>_<ticket>_<yyyymmdd>.xlsx`."""
    safe = "".join(
        ch if ch.isalnum() or ch in " -_" else "-" for ch in generation.screen_name
    ).strip()
    safe = "-".join(safe.split())[:80] or "testcase"
    parts = ["Testcase", safe]
    if generation.ticket:
        parts.append(generation.ticket)
    parts.append(date.today().strftime("%Y%m%d"))
    return "_".join(parts) + f".{suffix}"


async def build_xlsx(
    session: AsyncSession,
    generation: Generation,
    *,
    template_id: int | None = None,
    author: str = "",
) -> ExportResult:
    cases = await case_service.list_cases(session, generation.id)
    case_set = case_service.to_case_set(generation, cases)

    if generation.style_profile == "vlxp":
        template = await session.get(ExcelTemplate, template_id) if template_id else None
        content, unmapped = excel_writer_vlxp.build_xlsx_vlxp(
            case_set,
            template_path=resolve_path(template) if template else BUILTIN_VLXP_TEMPLATE_PATH,
            sheet_name=template.sheet_name if template else BUILTIN_VLXP_SHEET_NAME,
            header_row=template.header_row if template else VLXP_HEADER_ROW,
            aliases=dict(template.column_alias_json or {}) if template else {},
            author=author,
        )
        return ExportResult(build_filename(generation), content, unmapped)

    template = (
        await session.get(ExcelTemplate, template_id)
        if template_id
        else await default_template(session)
    )
    content, unmapped = excel_writer.build_xlsx(
        case_set,
        template_path=resolve_path(template),
        sheet_name=template.sheet_name if template else None,
        header_row=template.header_row if template else None,
        aliases=dict(template.column_alias_json or {}) if template else {},
        author=author,
    )
    if template is not None and unmapped != list(template.unmapped_columns_json or []):
        template.unmapped_columns_json = unmapped
        await session.flush()
    return ExportResult(build_filename(generation), content, unmapped)


async def build_markdown(session: AsyncSession, generation: Generation) -> ExportResult:
    cases = await case_service.list_cases(session, generation.id)
    case_set = case_service.to_case_set(generation, cases)
    text = excel_writer.build_markdown(case_set)
    return ExportResult(build_filename(generation, "md"), text.encode("utf-8"), [])
