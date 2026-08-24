"""Danh sách miền cho phép — nguồn sự thật lúc chạy (SRS FR-9.6)."""

from __future__ import annotations

import ipaddress

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.allowed_model_host import AllowedModelHost
from app.providers.url_guard import HostRule


async def list_hosts(session: AsyncSession, *, only_active: bool = False) -> list[AllowedModelHost]:
    stmt = select(AllowedModelHost).order_by(AllowedModelHost.pattern)
    if only_active:
        stmt = stmt.where(AllowedModelHost.is_active)
    return list((await session.scalars(stmt)).all())


async def rules(session: AsyncSession) -> list[HostRule]:
    hosts = await list_hosts(session, only_active=True)
    return [HostRule(pattern=h.pattern, kind=h.kind) for h in hosts]


def classify(pattern: str) -> str:
    """Đoán loại: có dấu `/` và parse được thì là CIDR, còn lại là tên miền."""
    try:
        ipaddress.ip_network(pattern, strict=False)
        return "cidr"
    except ValueError:
        return "domain"


def is_risky(pattern: str) -> bool:
    """Mẫu trỏ vào mạng nội bộ — giao diện phải xác nhận hai bước."""
    kind = classify(pattern)
    if kind != "cidr":
        return pattern.strip().lower() in {"localhost", "127.0.0.1", "::1"}
    network = ipaddress.ip_network(pattern, strict=False)
    return network.is_private or network.is_loopback or network.is_link_local
