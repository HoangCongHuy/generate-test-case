"""Hồ sơ mô hình, gồm loại tuỳ chỉnh M3 (SRS FR-10)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.provider_profile import ProviderProfile
from app.providers import payload_template, registry
from app.providers.base import HealthResult
from app.providers.url_guard import HostRule, UrlBlocked, check_url

DEFAULT_PAYLOAD_TEMPLATE: dict[str, Any] = {
    "model": "{{model}}",
    "messages": [
        {"role": "system", "content": "{{system}}"},
        {"role": "user", "content": "{{user}}"},
    ],
    "max_tokens": "{{max_tokens}}",
    "temperature": "{{temperature}}",
}
DEFAULT_RESPONSE_PATH = "$.choices[0].message.content"


async def list_visible(session: AsyncSession, user_id: int) -> list[ProviderProfile]:
    """Hồ sơ của chính mình + hồ sơ dùng chung (owner NULL)."""
    return list(
        (
            await session.scalars(
                select(ProviderProfile)
                .where(
                    or_(
                        ProviderProfile.owner_user_id == user_id,
                        ProviderProfile.owner_user_id.is_(None),
                    )
                )
                .order_by(ProviderProfile.kind, ProviderProfile.name)
            )
        ).all()
    )


async def get_visible(
    session: AsyncSession, profile_id: int, user_id: int
) -> ProviderProfile | None:
    return await session.scalar(
        select(ProviderProfile).where(
            ProviderProfile.id == profile_id,
            or_(
                ProviderProfile.owner_user_id == user_id,
                ProviderProfile.owner_user_id.is_(None),
            ),
        )
    )


def can_edit(profile: ProviderProfile, user_id: int, is_admin: bool) -> bool:
    if profile.owner_user_id == user_id:
        return True
    return profile.owner_user_id is None and is_admin


def validate(data: dict[str, Any], host_rules: list[HostRule]) -> list[str]:
    """Trả về danh sách lỗi bằng tiếng Việt; rỗng nghĩa là hợp lệ."""
    errors: list[str] = []
    kind = data.get("kind")

    if not (data.get("name") or "").strip():
        errors.append("Chưa nhập tên hiển thị cho hồ sơ.")

    if kind == "custom":
        url = (data.get("endpoint_url") or "").strip()
        if not url:
            errors.append("Hồ sơ tuỳ chỉnh phải có URL đầy đủ.")
        else:
            try:
                check_url(url, host_rules)
            except UrlBlocked as exc:
                errors.append(str(exc))
        try:
            payload_template.validate_template(data.get("payload_template") or {})
        except payload_template.TemplateError as exc:
            errors.append(str(exc))
        if not (data.get("response_path") or "").strip():
            errors.append("Chưa khai báo đường dẫn JSON tới nội dung trả về.")

    if kind == "openai_compatible":
        url = (data.get("endpoint_url") or "").strip()
        if url:
            try:
                check_url(url, host_rules)
            except UrlBlocked as exc:
                errors.append(str(exc))

    max_tokens = data.get("max_tokens")
    if isinstance(max_tokens, int) and not 256 <= max_tokens <= 200_000:
        errors.append("Hạn mức token phải nằm trong khoảng 256 đến 200000.")

    per_call = data.get("groups_per_call")
    if isinstance(per_call, int) and not 0 <= per_call <= 8:
        errors.append("Số nhóm mỗi lượt phải từ 0 đến 8 (0 nghĩa là sinh một lượt).")

    if (
        data.get("auth_mode") in ("header", "query")
        and not (data.get("auth_param_name") or "").strip()
    ):
        errors.append("Kiểu xác thực này cần tên header hoặc tên tham số truy vấn.")

    return errors


async def test_profile(
    profile: ProviderProfile, host_rules: list[HostRule], model: str | None = None
) -> HealthResult:
    try:
        provider = registry.build(profile, None, model=model, host_rules=host_rules)
    except (UrlBlocked, registry.ProviderConfigError) as exc:
        return HealthResult(ok=False, message=str(exc))
    return await provider.health_check()


def export_json(profile: ProviderProfile) -> dict[str, Any]:
    """Xuất hồ sơ để chia sẻ — **không kèm API key** (SRS FR-10.11)."""
    return {
        "name": profile.name,
        "kind": profile.kind,
        "builtin_code": profile.builtin_code,
        "endpoint_url": profile.endpoint_url,
        "http_method": profile.http_method,
        "headers_json": profile.headers_json,
        "auth_mode": profile.auth_mode,
        "auth_param_name": profile.auth_param_name,
        "payload_template": profile.payload_template,
        "response_path": profile.response_path,
        "usage_path_json": profile.usage_path_json,
        "image_format": profile.image_format,
        "supports_vision": profile.supports_vision,
        "supports_json_schema": profile.supports_json_schema,
        "default_model": profile.default_model,
        "models_json": list(profile.models_json or []),
        "timeout_s": profile.timeout_s,
        "max_tokens": profile.max_tokens,
        "groups_per_call": profile.groups_per_call,
        "verify_tls": profile.verify_tls,
    }
