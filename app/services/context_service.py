"""Bộ ngữ cảnh và Taxonomy — cả hai lưu theo phiên bản, chỉ thêm không ghi đè."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.context_preset import ContextPreset, ContextPresetVersion
from app.models.generation_context import GenerationContext
from app.models.taxonomy_version import TaxonomyVersion


async def list_presets(session: AsyncSession, *, only_active: bool = True) -> list[ContextPreset]:
    stmt = select(ContextPreset).order_by(ContextPreset.name)
    if only_active:
        stmt = stmt.where(ContextPreset.is_active)
    return list((await session.scalars(stmt)).all())


async def current_version(session: AsyncSession, preset_id: int) -> ContextPresetVersion | None:
    return await session.scalar(
        select(ContextPresetVersion).where(
            ContextPresetVersion.context_preset_id == preset_id,
            ContextPresetVersion.is_current,
        )
    )


async def current_versions(
    session: AsyncSession, preset_ids: list[int]
) -> list[ContextPresetVersion]:
    """Phiên bản đang dùng của nhiều bộ ngữ cảnh, **giữ đúng thứ tự người dùng chọn**.

    Thứ tự ghép đổi thì prompt đổi, nên không dùng thứ tự trả về của CSDL.
    """
    if not preset_ids:
        return []
    rows = (
        await session.scalars(
            select(ContextPresetVersion)
            .where(
                ContextPresetVersion.context_preset_id.in_(preset_ids),
                ContextPresetVersion.is_current,
            )
            .options(selectinload(ContextPresetVersion.preset))
        )
    ).all()
    by_preset = {v.context_preset_id: v for v in rows}
    return [by_preset[pid] for pid in preset_ids if pid in by_preset]


async def versions_for_generation(
    session: AsyncSession, generation_id: int
) -> list[ContextPresetVersion]:
    return list(
        (
            await session.scalars(
                select(ContextPresetVersion)
                .join(
                    GenerationContext,
                    GenerationContext.context_preset_version_id == ContextPresetVersion.id,
                )
                .where(GenerationContext.generation_id == generation_id)
                .options(selectinload(ContextPresetVersion.preset))
                .order_by(GenerationContext.seq)
            )
        ).all()
    )


async def list_versions(session: AsyncSession, preset_id: int) -> list[ContextPresetVersion]:
    return list(
        (
            await session.scalars(
                select(ContextPresetVersion)
                .where(ContextPresetVersion.context_preset_id == preset_id)
                .order_by(ContextPresetVersion.version_no.desc())
            )
        ).all()
    )


async def save_preset_version(
    session: AsyncSession,
    *,
    preset_id: int,
    content_md: str,
    change_note: str | None,
    user_id: int | None,
) -> ContextPresetVersion:
    """Sửa bộ ngữ cảnh = **chèn phiên bản mới** (SRS FR-3.4), không UPDATE nội dung cũ."""
    latest = await session.scalar(
        select(func.max(ContextPresetVersion.version_no)).where(
            ContextPresetVersion.context_preset_id == preset_id
        )
    )
    current = await current_version(session, preset_id)
    if current is not None:
        current.is_current = False
        await session.flush()  # nhả chỉ mục duy nhất từng phần trước khi chèn bản mới

    version = ContextPresetVersion(
        context_preset_id=preset_id,
        version_no=(latest or 0) + 1,
        content_md=content_md,
        change_note=change_note,
        is_current=True,
        created_by=user_id,
    )
    session.add(version)
    await session.flush()
    return version


async def create_preset(
    session: AsyncSession,
    *,
    name: str,
    description: str | None,
    content_md: str,
    user_id: int | None,
) -> ContextPreset:
    """Tạo bộ ngữ cảnh mới kèm phiên bản đầu tiên (đang dùng). Tên phải là duy nhất."""
    existing = await session.scalar(select(ContextPreset).where(ContextPreset.name == name))
    if existing is not None:
        raise ValueError(f"Đã có bộ ngữ cảnh tên “{name}”.")
    preset = ContextPreset(
        name=name,
        description=description,
        is_active=True,
        is_seeded=False,
        created_by=user_id,
    )
    session.add(preset)
    await session.flush()
    version = ContextPresetVersion(
        context_preset_id=preset.id,
        version_no=1,
        content_md=content_md,
        change_note="Tạo mới",
        is_current=True,
        created_by=user_id,
    )
    session.add(version)
    await session.flush()
    return preset


async def current_taxonomy(session: AsyncSession) -> TaxonomyVersion | None:
    return await session.scalar(select(TaxonomyVersion).where(TaxonomyVersion.is_current))


async def list_taxonomy_versions(session: AsyncSession) -> list[TaxonomyVersion]:
    return list(
        (
            await session.scalars(
                select(TaxonomyVersion).order_by(TaxonomyVersion.version_no.desc())
            )
        ).all()
    )


async def save_taxonomy_version(
    session: AsyncSession, *, content_md: str, change_note: str | None, user_id: int | None
) -> TaxonomyVersion:
    latest = await session.scalar(select(func.max(TaxonomyVersion.version_no)))
    current = await current_taxonomy(session)
    if current is not None:
        current.is_current = False
        await session.flush()

    version = TaxonomyVersion(
        version_no=(latest or 0) + 1,
        content_md=content_md,
        change_note=change_note,
        is_current=True,
        created_by=user_id,
    )
    session.add(version)
    await session.flush()
    return version
