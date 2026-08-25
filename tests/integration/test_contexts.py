"""Tạo bộ ngữ cảnh mới ở admin/contexts (SRS FR-3.4).

Dùng CSDL thật (Postgres) như CI. Tạo mới phải sinh ngay phiên bản đầu tiên đang dùng,
và tên trùng phải bị từ chối vì có ràng buộc duy nhất.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import delete

from app.db import get_sessionmaker
from app.models.context_preset import ContextPreset, ContextPresetVersion
from app.services import context_service


async def _xoa(pid: int) -> None:
    async with get_sessionmaker()() as session:
        await session.execute(
            delete(ContextPresetVersion).where(ContextPresetVersion.context_preset_id == pid)
        )
        await session.execute(delete(ContextPreset).where(ContextPreset.id == pid))
        await session.commit()


async def test_tao_moi_sinh_phien_ban_dau_dang_dung() -> None:
    name = f"NC-{uuid.uuid4().hex[:8]}"
    async with get_sessionmaker()() as session:
        preset = await context_service.create_preset(
            session,
            name=name,
            description="mô tả thử",
            content_md="# nội dung ban đầu",
            user_id=None,
        )
        await session.commit()
        pid = preset.id

    try:
        async with get_sessionmaker()() as session:
            versions = await context_service.list_versions(session, pid)
            assert len(versions) == 1
            assert versions[0].version_no == 1
            assert versions[0].is_current
            assert versions[0].content_md == "# nội dung ban đầu"

            # Bộ mới phải xuất hiện trong danh sách (kể cả khi chỉ lấy bản đang hoạt động).
            presets = await context_service.list_presets(session, only_active=True)
            assert any(p.id == pid for p in presets)
    finally:
        await _xoa(pid)


async def test_trung_ten_bi_tu_choi() -> None:
    name = f"NC-{uuid.uuid4().hex[:8]}"
    async with get_sessionmaker()() as session:
        first = await context_service.create_preset(
            session, name=name, description=None, content_md="x", user_id=None
        )
        await session.commit()
        pid = first.id

    try:
        async with get_sessionmaker()() as session:
            with pytest.raises(ValueError):
                await context_service.create_preset(
                    session, name=name, description=None, content_md="y", user_id=None
                )
    finally:
        await _xoa(pid)
