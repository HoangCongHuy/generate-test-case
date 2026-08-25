"""Registry dựng đúng lớp provider cho ba hồ sơ gắn sẵn OpenCode (SRS FR-2.2, FR-10)."""

from __future__ import annotations

import pytest

from app.models.api_credential import ApiCredential
from app.models.provider_profile import ProviderProfile
from app.providers import registry
from app.providers.anthropic_provider import AnthropicProvider
from app.providers.openai_provider import OpenAIProvider
from app.security.crypto import encrypt_api_key


@pytest.fixture(autouse=True)
def _bo_qua_kiem_tra_mien(monkeypatch):
    """`check_url` phân giải DNS thật — kiểm thử đơn vị không được phụ thuộc mạng.
    Phần chặn SSRF đã có bài riêng ở `tests/unit/test_url_guard.py`."""
    monkeypatch.setattr(registry, "check_url", lambda url, rules: url)


def _profile(code: str, **overrides) -> ProviderProfile:
    profile = ProviderProfile(
        name=f"KT-{code}",
        kind="builtin",
        builtin_code=code,
        default_model="model-nao-do",
        headers_json=[],
        models_json=[],
        supports_vision=False,
        supports_json_schema=True,
        image_format="none",
        timeout_s=120,
        verify_tls=True,
    )
    for key, value in overrides.items():
        setattr(profile, key, value)
    return profile


def _credential() -> ApiCredential:
    return ApiCredential(label="KT", api_key_encrypted=encrypt_api_key("oc-test"))


@pytest.mark.parametrize(
    ("code", "base_url"),
    [
        ("opencode_zen", "https://opencode.ai/zen/v1"),
        ("opencode_go", "https://opencode.ai/zen/go/v1"),
    ],
)
def test_gateway_opencode_dung_lai_lop_openai(code: str, base_url: str) -> None:
    provider = registry.build(_profile(code), _credential(), model="deepseek-v4-pro")
    assert isinstance(provider, OpenAIProvider)
    assert provider._base_url == base_url
    assert provider.model == "deepseek-v4-pro"


def test_zen_claude_dung_lop_anthropic_voi_bearer() -> None:
    provider = registry.build(
        _profile("opencode_zen_claude", image_format="anthropic_base64", supports_vision=True),
        _credential(),
        model="claude-sonnet-5",
    )
    assert isinstance(provider, AnthropicProvider)
    assert provider._base_url == "https://opencode.ai/zen"
    headers = provider._headers()
    assert headers["authorization"] == "Bearer oc-test"
    assert "x-api-key" not in headers


def test_co_kha_nang_lay_tu_ho_so_chu_khong_gan_cung() -> None:
    """Quản trị tắt ép JSON cho model gateway không nuốt `response_format` (FR-10.6)."""
    provider = registry.build(
        _profile("opencode_go", supports_json_schema=False), _credential(), model="glm-5.3"
    )
    assert provider.capabilities.supports_json_schema is False
