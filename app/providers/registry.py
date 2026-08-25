"""Dựng một `LLMProvider` cụ thể từ hồ sơ + bộ kết nối.

Đây là **nơi duy nhất** trong ứng dụng được gọi hàm giải mã API key (CODEBASE §6).
Mọi request ra ngoài đều đi qua `url_guard` trước.
"""

from __future__ import annotations

from typing import Any

from app.models.api_credential import ApiCredential
from app.models.provider_profile import ProviderProfile
from app.providers.anthropic_provider import AnthropicProvider
from app.providers.base import LLMProvider, ModelCapabilities
from app.providers.custom_provider import CustomProvider
from app.providers.gemini_provider import GeminiProvider
from app.providers.openai_provider import OpenAIProvider
from app.providers.url_guard import HostRule, check_url
from app.security.crypto import decrypt_api_key

DEFAULT_BASE_URLS = {
    "anthropic": "https://api.anthropic.com",
    "openai": "https://api.openai.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
    "opencode_zen": "https://opencode.ai/zen/v1",
    "opencode_go": "https://opencode.ai/zen/go/v1",
    "opencode_zen_claude": "https://opencode.ai/zen",
}

OPENAI_COMPATIBLE_BUILTINS = ("opencode_zen", "opencode_go")


class ProviderConfigError(ValueError):
    """Hồ sơ khai báo thiếu hoặc sai — hỏng trước khi gọi mạng."""


def _plain_key(credential: ApiCredential | None) -> str | None:
    if credential is None or not credential.api_key_encrypted:
        return None
    return decrypt_api_key(credential.api_key_encrypted)


def resolve_model(
    profile: ProviderProfile, credential: ApiCredential | None, override: str | None = None
) -> str:
    model = override or (credential.model if credential else None) or profile.default_model
    if not model:
        raise ProviderConfigError(
            "Chưa chọn model. Chọn hoặc nhập tên model trước khi sinh testcase."
        )
    return model


def build(
    profile: ProviderProfile,
    credential: ApiCredential | None,
    *,
    model: str | None = None,
    host_rules: list[HostRule] | None = None,
) -> LLMProvider:
    api_key = _plain_key(credential)
    resolved_model = resolve_model(profile, credential, model)
    rules = host_rules or []

    if profile.kind == "builtin":
        return _build_builtin(profile, api_key, resolved_model, rules)
    if profile.kind == "openai_compatible":
        return _build_openai_compatible(profile, credential, api_key, resolved_model, rules)
    if profile.kind == "custom":
        return _build_custom(profile, api_key, resolved_model, rules)
    raise ProviderConfigError(f"Loại hồ sơ không hỗ trợ: {profile.kind}")


def _build_builtin(
    profile: ProviderProfile, api_key: str | None, model: str, rules: list[HostRule]
) -> LLMProvider:
    code = profile.builtin_code
    base_url = profile.endpoint_url or DEFAULT_BASE_URLS.get(code or "", "")
    if not api_key:
        raise ProviderConfigError(
            "Nhà cung cấp này bắt buộc phải có API key. Thêm key ở Cài đặt của tôi."
        )
    check_url(base_url, rules)

    if code == "anthropic":
        return AnthropicProvider(
            api_key=api_key,
            model=model,
            base_url=base_url,
            timeout_s=profile.timeout_s,
            verify_tls=profile.verify_tls,
        )
    if code == "openai":
        return OpenAIProvider(
            api_key=api_key,
            model=model,
            base_url=base_url,
            timeout_s=profile.timeout_s,
            verify_tls=profile.verify_tls,
        )
    if code in OPENAI_COMPATIBLE_BUILTINS:
        return OpenAIProvider(
            api_key=api_key,
            model=model,
            base_url=base_url,
            timeout_s=profile.timeout_s,
            verify_tls=profile.verify_tls,
            supports_json_schema=profile.supports_json_schema,
            supports_vision=profile.supports_vision,
        )
    if code == "opencode_zen_claude":
        return AnthropicProvider(
            api_key=api_key,
            model=model,
            base_url=base_url,
            timeout_s=profile.timeout_s,
            verify_tls=profile.verify_tls,
            auth_style="bearer",
        )
    if code == "gemini":
        return GeminiProvider(
            api_key=api_key,
            model=model,
            base_url=base_url,
            timeout_s=profile.timeout_s,
            verify_tls=profile.verify_tls,
        )
    raise ProviderConfigError(f"Nhà cung cấp gắn sẵn không rõ: {code}")


def _build_openai_compatible(
    profile: ProviderProfile,
    credential: ApiCredential | None,
    api_key: str | None,
    model: str,
    rules: list[HostRule],
) -> LLMProvider:
    base_url = (credential.base_url if credential else None) or profile.endpoint_url
    if not base_url:
        raise ProviderConfigError(
            "Hồ sơ tương thích OpenAI phải có base URL. Nhập ở bộ kết nối hoặc ở hồ sơ."
        )
    check_url(base_url, rules)
    return OpenAIProvider(
        api_key=api_key,
        model=model,
        base_url=base_url,
        timeout_s=profile.timeout_s,
        verify_tls=profile.verify_tls,
        supports_json_schema=profile.supports_json_schema,
        supports_vision=profile.supports_vision,
    )


def _build_custom(
    profile: ProviderProfile, api_key: str | None, model: str, rules: list[HostRule]
) -> LLMProvider:
    if not profile.endpoint_url:
        raise ProviderConfigError("Hồ sơ tuỳ chỉnh phải có URL đầy đủ.")
    check_url(profile.endpoint_url, rules)
    usage: dict[str, str] = dict(profile.usage_path_json or {})
    return CustomProvider(
        model=model,
        endpoint_url=profile.endpoint_url,
        http_method=profile.http_method,
        headers=list(profile.headers_json or []),
        auth_mode=profile.auth_mode,
        auth_param_name=profile.auth_param_name,
        api_key=api_key,
        template=dict(profile.payload_template or {}),
        response_path=profile.response_path or "$.choices[0].message.content",
        usage_paths=usage,
        capabilities=ModelCapabilities(
            supports_vision=profile.supports_vision,
            supports_json_schema=profile.supports_json_schema,
            image_format=profile.image_format,  # type: ignore[arg-type]
        ),
        timeout_s=profile.timeout_s,
        verify_tls=profile.verify_tls,
    )


def profile_capabilities(profile: ProviderProfile) -> dict[str, Any]:
    """Cờ khả năng để giao diện ẩn/khoá phần đính ảnh (FR-2.8)."""
    return {
        "supports_vision": profile.supports_vision,
        "supports_json_schema": profile.supports_json_schema,
        "image_format": profile.image_format,
    }
