"""Ô chọn model thay ô nhập tự do (SRS FR-2.7)."""

from __future__ import annotations

import httpx
import respx
from sqlalchemy import select

from app.db import get_sessionmaker
from app.models.api_credential import ApiCredential
from app.models.provider_profile import ProviderProfile
from app.security.crypto import encrypt_api_key
from app.services import auth_service, credential_service


async def _profile(session, **overrides) -> ProviderProfile:
    name = overrides.pop("name")
    profile = await session.scalar(select(ProviderProfile).where(ProviderProfile.name == name))
    if profile is None:
        profile = ProviderProfile(name=name, headers_json=[], **overrides)
        session.add(profile)
    else:
        for key, value in overrides.items():
            setattr(profile, key, value)
    await session.flush()
    return profile


async def _credential(session, user_id: int, profile: ProviderProfile, label: str, **kw):
    """Nhà cung cấp gắn sẵn bắt buộc có API key mới dựng được provider (registry).
    Không cấp key thì `list_models` rơi thẳng về danh sách dự phòng và không gọi mạng."""
    credential = await session.scalar(
        select(ApiCredential).where(ApiCredential.user_id == user_id, ApiCredential.label == label)
    )
    if credential is None:
        credential = ApiCredential(user_id=user_id, provider_profile_id=profile.id, label=label)
        session.add(credential)
    credential.provider_profile_id = profile.id
    credential.api_key_encrypted = encrypt_api_key("sk-kiem-thu-0000")
    credential.api_key_hint = "0000"
    for key, value in kw.items():
        setattr(credential, key, value)
    await session.flush()
    return credential


async def _user(session):
    user = await auth_service.find_by_username(session, "kiemthu_model")
    if user is None:
        user = await auth_service.create_user(
            session,
            username="kiemthu_model",
            full_name="Model",
            password="matkhau123",
            must_change_password=False,
        )
    return user


async def test_nha_cung_cap_gan_san_luon_dung_o_chon() -> None:
    """Kể cả khi không gọi được API liệt kê, vẫn phải là <select>, không cho gõ tay."""
    async with get_sessionmaker()() as session:
        profile = await _profile(
            session,
            name="KT-Anthropic",
            kind="builtin",
            builtin_code="anthropic",
            models_json=["claude-opus-5", "claude-sonnet-5"],
            default_model="claude-opus-5",
        )
        models = credential_service.models_for_profile(profile)
        assert models == ["claude-opus-5", "claude-sonnet-5"]
        assert credential_service.uses_select(profile, models) is True
        # Danh sách rỗng cũng vẫn ép chọn: nhà cung cấp gắn sẵn thì tên model là biết trước
        assert credential_service.uses_select(profile, []) is True
        await session.rollback()


async def test_diem_cuoi_noi_bo_khong_liet_ke_duoc_thi_cho_nhap_tay() -> None:
    """M3 trỏ tới API nội bộ: ép chọn từ danh sách rỗng là khoá người dùng ra khỏi model của họ."""
    async with get_sessionmaker()() as session:
        profile = await _profile(
            session,
            name="KT-Custom",
            kind="custom",
            endpoint_url="https://api.openai.com/v1/x",
            payload_template={"x": "{{user}}"},
            response_path="$.a",
            models_json=[],
        )
        assert credential_service.uses_select(profile, []) is False
        # Có danh sách thì vẫn dùng ô chọn
        assert credential_service.uses_select(profile, ["qwen-7b"]) is True
        await session.rollback()


@respx.mock
async def test_lay_dong_tu_nha_cung_cap_va_gop_voi_du_phong() -> None:
    respx.get("https://api.openai.com/v1/models").mock(
        return_value=httpx.Response(200, json={"data": [{"id": "gpt-5-moi"}, {"id": "gpt-4o"}]})
    )
    async with get_sessionmaker()() as session:
        user = await _user(session)
        profile = await _profile(
            session,
            name="KT-OpenAI",
            kind="builtin",
            builtin_code="openai",
            models_json=["gpt-4o", "gpt-cu-nhung-dang-dung"],
            default_model="gpt-4o",
        )
        credential = await _credential(
            session, user.id, profile, "KT-OpenAI-cred", model="gpt-cu-nhung-dang-dung"
        )
        await session.commit()
        credential_service.invalidate_models_cache(credential.id)
        models = await credential_service.list_models(session, credential)

    assert "gpt-5-moi" in models  # lấy được từ nhà cung cấp
    # Model đang dùng không được biến mất khỏi ô chọn dù nhà cung cấp không còn liệt kê
    assert "gpt-cu-nhung-dang-dung" in models


@respx.mock
async def test_khong_goi_duoc_thi_roi_ve_danh_sach_du_phong() -> None:
    respx.get("https://api.openai.com/v1/models").mock(
        return_value=httpx.Response(500, text="boom")
    )
    async with get_sessionmaker()() as session:
        user = await _user(session)
        profile = await _profile(
            session,
            name="KT-OpenAI-loi",
            kind="builtin",
            builtin_code="openai",
            models_json=["gpt-4o", "o3"],
            default_model="gpt-4o",
        )
        credential = await _credential(session, user.id, profile, "KT-OpenAI-loi-cred")
        await session.commit()
        credential_service.invalidate_models_cache(credential.id)
        models = await credential_service.list_models(session, credential)

    assert models == ["gpt-4o", "o3"]  # ô chọn không bao giờ rỗng


@respx.mock
async def test_co_bo_nho_dem_khong_hoi_lai_moi_lan() -> None:
    route = respx.get("https://api.openai.com/v1/models").mock(
        return_value=httpx.Response(200, json={"data": [{"id": "gpt-4o"}]})
    )
    async with get_sessionmaker()() as session:
        user = await _user(session)
        profile = await _profile(
            session,
            name="KT-Cache",
            kind="builtin",
            builtin_code="openai",
            models_json=[],
            default_model="gpt-4o",
        )
        credential = await _credential(session, user.id, profile, "KT-Cache-cred")
        await session.commit()
        credential_service.invalidate_models_cache(credential.id)
        await credential_service.list_models(session, credential)
        await credential_service.list_models(session, credential)
        await credential_service.list_models(session, credential)

    assert route.call_count == 1


@respx.mock
async def test_gateway_opencode_liet_ke_dong_va_gop_du_phong() -> None:
    """Zen/Go có `GET /models`; danh sách seed chỉ là dự phòng khi máy chủ không ra Internet."""
    respx.get("https://opencode.ai/zen/go/v1/models").mock(
        return_value=httpx.Response(
            200, json={"data": [{"id": "kimi-k3"}, {"id": "model-vua-ra-mat"}]}
        )
    )
    async with get_sessionmaker()() as session:
        user = await _user(session)
        profile = await _profile(
            session,
            name="KT-OpenCodeGo",
            kind="builtin",
            builtin_code="opencode_go",
            models_json=["deepseek-v4-pro", "kimi-k3"],
            default_model="deepseek-v4-pro",
        )
        credential = await _credential(
            session, user.id, profile, "KT-OpenCodeGo-cred", model="deepseek-v4-pro"
        )
        await session.commit()
        credential_service.invalidate_models_cache(credential.id)
        models = await credential_service.list_models(session, credential)

    assert credential_service.uses_select(profile, models) is True
    assert "model-vua-ra-mat" in models
    # Model đang dùng không được biến mất dù gateway không còn liệt kê
    assert "deepseek-v4-pro" in models
