"""Bộ kết nối mô hình của từng người (SRS FR-2)."""

from __future__ import annotations

import time
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.api_credential import ApiCredential
from app.models.provider_profile import ProviderProfile
from app.providers import registry
from app.providers.base import HealthResult
from app.providers.url_guard import HostRule, UrlBlocked
from app.security.crypto import encrypt_api_key, key_hint
from app.services import host_service

# Bộ nhớ đệm danh sách model (FR-2.7): hỏi nhà cung cấp mỗi lần đổi ô chọn là chậm và
# tốn hạn mức. Nằm trong tiến trình nên tự mất khi khởi động lại — đủ cho quy mô này.
_MODELS_TTL_S = 600
_models_cache: dict[int, tuple[float, list[str]]] = {}


def _models_cache_get(credential_id: int) -> list[str] | None:
    entry = _models_cache.get(credential_id)
    if entry is None or time.monotonic() - entry[0] > _MODELS_TTL_S:
        return None
    return entry[1]


def _models_cache_put(credential_id: int, models: list[str]) -> None:
    _models_cache[credential_id] = (time.monotonic(), models)


def invalidate_models_cache(credential_id: int) -> None:
    _models_cache.pop(credential_id, None)


async def list_for_user(session: AsyncSession, user_id: int) -> list[ApiCredential]:
    return list(
        (
            await session.scalars(
                select(ApiCredential)
                .where(ApiCredential.user_id == user_id)
                .options(selectinload(ApiCredential.profile))
                .order_by(ApiCredential.is_default.desc(), ApiCredential.label)
            )
        ).all()
    )


async def get_owned(
    session: AsyncSession, credential_id: int, user_id: int
) -> ApiCredential | None:
    """Chỉ trả về nếu đúng chủ sở hữu — kiểm tra quyền ở tầng server (NFR-S8)."""
    return await session.scalar(
        select(ApiCredential)
        .where(ApiCredential.id == credential_id, ApiCredential.user_id == user_id)
        .options(selectinload(ApiCredential.profile))
    )


async def default_for_user(session: AsyncSession, user_id: int) -> ApiCredential | None:
    return await session.scalar(
        select(ApiCredential)
        .where(ApiCredential.user_id == user_id, ApiCredential.is_default)
        .options(selectinload(ApiCredential.profile))
    )


async def _clear_default(session: AsyncSession, user_id: int) -> None:
    for existing in await list_for_user(session, user_id):
        if existing.is_default:
            existing.is_default = False
    await session.flush()


async def create(
    session: AsyncSession,
    *,
    user_id: int,
    profile_id: int,
    label: str,
    api_key: str | None,
    base_url: str | None,
    model: str | None,
    is_default: bool,
) -> ApiCredential:
    if is_default:
        await _clear_default(session, user_id)
    credential = ApiCredential(
        user_id=user_id,
        provider_profile_id=profile_id,
        label=label.strip(),
        base_url=(base_url or "").strip() or None,
        model=(model or "").strip() or None,
        is_default=is_default,
    )
    if api_key:
        credential.api_key_encrypted = encrypt_api_key(api_key)
        credential.api_key_hint = key_hint(api_key)
    session.add(credential)
    await session.flush()
    return credential


async def update(
    session: AsyncSession,
    credential: ApiCredential,
    *,
    label: str,
    api_key: str | None,
    base_url: str | None,
    model: str | None,
    is_default: bool,
) -> None:
    if is_default and not credential.is_default:
        await _clear_default(session, credential.user_id)
    credential.label = label.strip()
    credential.base_url = (base_url or "").strip() or None
    credential.model = (model or "").strip() or None
    credential.is_default = is_default
    # Ô key để trống = giữ nguyên key cũ. Không có đường nào đọc lại key để hiển thị.
    if api_key:
        credential.api_key_encrypted = encrypt_api_key(api_key)
        credential.api_key_hint = key_hint(api_key)
    await session.flush()


async def test_connection(
    session: AsyncSession, credential: ApiCredential, host_rules: list[HostRule]
) -> HealthResult:
    profile: ProviderProfile = credential.profile
    try:
        provider = registry.build(profile, credential, host_rules=host_rules)
    except UrlBlocked as exc:
        result = HealthResult(ok=False, message=str(exc))
    except registry.ProviderConfigError as exc:
        result = HealthResult(ok=False, message=str(exc))
    else:
        result = await provider.health_check()

    credential.last_check_at = datetime.now(UTC)
    credential.last_check_ok = result.ok
    credential.last_check_message = (result.message or "")[:2000]
    await session.flush()
    return result


async def list_models(session: AsyncSession, credential: ApiCredential) -> list[str]:
    """Danh sách model cho ô chọn (SRS FR-2.7).

    Ưu tiên hỏi thẳng nhà cung cấp — tên model đổi liên tục, danh sách chép tay sẽ cũ đi.
    Không gọi được (máy chủ không ra Internet, API không hỗ trợ liệt kê, key sai) thì rơi
    về `provider_profile.models_json` để ô chọn không bao giờ rỗng.
    """
    profile = credential.profile
    fallback = [str(m) for m in (profile.models_json or []) if m]

    cached = _models_cache_get(credential.id)
    if cached is not None:
        return cached or fallback

    fetched: list[str] = []
    rules = await host_service.rules(session)
    try:
        provider = registry.build(profile, credential, host_rules=rules)
    except (UrlBlocked, registry.ProviderConfigError):
        provider = None
    if provider is not None and hasattr(provider, "list_models"):
        fetched = await provider.list_models()

    _models_cache_put(credential.id, fetched)
    if not fetched:
        return fallback
    # Gộp để model đang dùng không biến mất khỏi ô chọn khi nhà cung cấp đổi danh sách
    return sorted(set(fetched) | set(fallback))


def models_for_profile(profile: ProviderProfile) -> list[str]:
    """Danh sách dùng khi chưa có bộ kết nối (màn tạo mới, màn hồ sơ)."""
    return [str(m) for m in (profile.models_json or []) if m]


def uses_select(profile: ProviderProfile, models: list[str]) -> bool:
    """Nhà cung cấp gắn sẵn **luôn** dùng ô chọn.

    M2/M3 trỏ tới điểm cuối nội bộ thì hệ thống không thể biết trước tên model, nên vẫn
    cho nhập tay khi không liệt kê được — không có danh sách mà ép chọn là khoá người dùng
    ra khỏi chính model của họ.
    """
    return profile.kind == "builtin" or bool(models)
