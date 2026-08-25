"""Luồng sinh đầu-cuối với mô hình giả lập (SRS AC-F1, FR-5.3, FR-6)."""

from __future__ import annotations

import json

import httpx
import pytest
import respx
from sqlalchemy import delete, select

from app.db import get_sessionmaker
from app.models.api_credential import ApiCredential
from app.models.generation import Generation
from app.models.provider_profile import ProviderProfile
from app.services import auth_service, case_service, generation_service
from app.services.generation_service import GenerationInput

# Dùng miền có thật và nằm trong allowlist hạt giống: `url_guard` phân giải DNS **trước**
# khi gọi, mà respx chỉ giả lập tầng HTTP chứ không giả lập DNS. Một miền bịa sẽ bị chặn
# ngay ở cổng bảo mật — đúng hành vi production, nhưng làm bài kiểm thử không tới được
# phần cần kiểm.
ENDPOINT = "https://api.openai.com/v1/chat/completions"
BASE_URL = "https://api.openai.com/v1"

GOOD = {
    "screen_name": "Sửa danh mục",
    "ticket": "VLMS-3154",
    "general_preconditions": ["Đăng nhập quản trị"],
    "skipped_groups": [{"group": "H", "reason": "Tài liệu không nêu"}],
    "error_messages": [],
    "cases": [
        {
            "code": "TC-E1",
            "group": "E",
            "title": "Lưu thành công",
            "precondition": "Mở màn",
            "steps": ["Mở", "Lưu"],
            "data": "hợp lệ",
            "expected": "Đã ghi",
            "case_type": "normal",
            "priority": "Cao",
        },
        {
            "code": "TC-G1",
            "group": "G",
            "title": "Chặn phía server",
            "precondition": "Mở màn",
            "steps": ["Gửi thẳng"],
            "data": "bản ghi ngừng",
            "expected": "Từ chối",
            "case_type": "abnormal",
            "priority": "Cao",
        },
    ],
}


@pytest.fixture
async def setup():
    async with get_sessionmaker()() as session:
        user = await auth_service.find_by_username(session, "kiemthu_flow")
        if user is None:
            user = await auth_service.create_user(
                session,
                username="kiemthu_flow",
                full_name="Flow",
                password="matkhau123",
                must_change_password=False,
            )
        profile = await session.scalar(
            select(ProviderProfile).where(ProviderProfile.name == "Giả lập kiểm thử")
        )
        if profile is None:
            profile = ProviderProfile(
                name="Giả lập kiểm thử",
                kind="openai_compatible",
                headers_json=[],
                supports_json_schema=True,
                default_model="qwen",
                auth_mode="none",
            )
            session.add(profile)
        # Luôn đặt lại URL: bản ghi còn sót từ lần chạy trước phải được cập nhật,
        # nếu không bài kiểm thử im lặng chạy với cấu hình cũ.
        profile.endpoint_url = BASE_URL
        await session.flush()
        credential = await session.scalar(
            select(ApiCredential).where(
                ApiCredential.user_id == user.id, ApiCredential.label == "Giả lập"
            )
        )
        if credential is None:
            credential = ApiCredential(
                user_id=user.id, provider_profile_id=profile.id, label="Giả lập", model="qwen"
            )
            session.add(credential)
        credential.base_url = BASE_URL
        credential.provider_profile_id = profile.id
        await session.commit()
        return user.id, credential.id


async def _run(user_id: int, credential_id: int) -> int:
    async with get_sessionmaker()() as session:
        from app.models.user import User

        user = await session.get(User, user_id)
        generation = await generation_service.create(
            session,
            user,
            GenerationInput(
                screen_name="Sửa danh mục",
                ticket="VLMS-3154",
                context_preset_ids=[],
                groups=list("ABCDEFGH"),
                credential_id=credential_id,
                model="qwen",
                extra_note=None,
                document_text="Màn hình có trường Tên danh mục bắt buộc.",
            ),
        )
        await session.commit()
        gid = generation.id
    await generation_service.run(get_sessionmaker(), gid)
    return gid


@respx.mock
async def test_luong_sinh_thanh_cong_luu_du_bon_phan_cua_caseset(setup) -> None:
    user_id, credential_id = setup
    respx.post(ENDPOINT).mock(
        return_value=httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": json.dumps(GOOD)}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 200},
            },
        )
    )
    gid = await _run(user_id, credential_id)
    async with get_sessionmaker()() as session:
        generation = await session.get(Generation, gid)
        assert generation.status == "done"
        assert generation.token_in == 100
        assert generation.original_caseset_json is not None  # bản gốc bất biến
        assert generation.general_preconditions == ["Đăng nhập quản trị"]
        assert generation.skipped_groups[0]["group"] == "H"
        cases = await case_service.list_cases(session, gid)
        assert [c.case_code for c in cases] == ["TC-E1", "TC-G1"]
        assert case_service.missing_required(cases) == ["F"]  # FR-6.9


@respx.mock
async def test_json_sai_luoc_do_thi_thu_lai_dung_mot_lan(setup) -> None:
    """SRS FR-5.3."""
    user_id, credential_id = setup
    bad = {"screen_name": "X", "cases": [{"code": "SAI", "group": "Z"}]}
    route = respx.post(ENDPOINT).mock(
        side_effect=[
            httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(bad)}}]}),
            httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(GOOD)}}]}),
        ]
    )
    gid = await _run(user_id, credential_id)
    async with get_sessionmaker()() as session:
        generation = await session.get(Generation, gid)
        assert generation.status == "done"
        assert generation.attempt_count == 2
    assert route.call_count == 2
    # Lần hai phải kèm mô tả lỗi lược đồ để mô hình tự sửa
    assert "không đúng lược đồ" in route.calls[1].request.content.decode()


@respx.mock
async def test_sai_luoc_do_hai_lan_thi_bao_that_bai_va_giu_json_tho(setup) -> None:
    user_id, credential_id = setup
    bad = {"screen_name": "X", "cases": [{"code": "SAI", "group": "Z"}]}
    respx.post(ENDPOINT).mock(
        return_value=httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(bad)}}]}
        )
    )
    gid = await _run(user_id, credential_id)
    async with get_sessionmaker()() as session:
        generation = await session.get(Generation, gid)
        assert generation.status == "failed"
        assert "không đúng cấu trúc" in generation.error_message
        assert "SAI" in generation.error_message  # JSON thô để không mất công


@respx.mock
async def test_loi_nha_cung_cap_ha_canh_vao_trang_thai_that_bai(setup) -> None:
    user_id, credential_id = setup
    respx.post(ENDPOINT).mock(
        return_value=httpx.Response(429, text='{"error":"quota exceeded for org"}')
    )
    gid = await _run(user_id, credential_id)
    async with get_sessionmaker()() as session:
        generation = await session.get(Generation, gid)
        assert generation.status == "failed"
        assert "hết hạn mức" in generation.error_message
        assert "quota exceeded for org" in generation.error_message  # nguyên văn


@respx.mock
async def test_lich_su_chi_hien_lan_sinh_cua_minh(setup) -> None:
    user_id, credential_id = setup
    respx.post(ENDPOINT).mock(
        return_value=httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(GOOD)}}]}
        )
    )
    await _run(user_id, credential_id)
    async with get_sessionmaker()() as session:
        mine = await generation_service.list_history(session, user_id)
        assert mine and all(g.user_id == user_id for g in mine)
        others = await generation_service.list_history(session, user_id + 99999)
        assert others == []


@pytest.fixture(autouse=True)
async def _cleanup():
    yield
    async with get_sessionmaker()() as session:
        user = await auth_service.find_by_username(session, "kiemthu_flow")
        if user:
            await session.execute(delete(Generation).where(Generation.user_id == user.id))
        await session.commit()


@respx.mock
async def test_sinh_bo_sung_mot_nhom_giu_nguyen_case_dang_co(setup) -> None:
    """SRS FR-5.10 — nút 'Sinh thêm nhóm F' trên dải cảnh báo."""
    user_id, credential_id = setup
    respx.post(ENDPOINT).mock(
        return_value=httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(GOOD)}}]}
        )
    )
    gid = await _run(user_id, credential_id)

    supplement = {
        **GOOD,
        "cases": [
            {
                "code": "TC-F1",
                "group": "F",
                "title": "Người dùng thường bị lọc theo tổ chức",
                "precondition": "Hai đơn vị khác nhánh",
                "steps": ["Đăng nhập tài khoản thường"],
                "data": "tài khoản gắn đơn vị X",
                "expected": "Chỉ thấy đơn vị X",
                "case_type": "normal",
                "priority": "Cao",
            }
        ],
    }
    respx.post(ENDPOINT).mock(
        return_value=httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(supplement)}}]}
        )
    )
    added = await generation_service.regenerate_group(get_sessionmaker(), gid, "F")
    assert added == 1

    async with get_sessionmaker()() as session:
        cases = await case_service.list_cases(session, gid)
        codes = [c.case_code for c in cases]
        assert codes == ["TC-E1", "TC-G1", "TC-F1"]  # case cũ còn nguyên
        assert case_service.missing_required(cases) == []  # đủ E/F/G


@respx.mock
async def test_sinh_bo_sung_khong_lam_trung_ma_case(setup) -> None:
    """Mô hình hay đánh mã lại từ đầu — hệ thống phải tự dịch sang mã còn trống."""
    user_id, credential_id = setup
    respx.post(ENDPOINT).mock(
        return_value=httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(GOOD)}}]}
        )
    )
    gid = await _run(user_id, credential_id)

    trung = {**GOOD, "cases": [{**GOOD["cases"][0], "code": "TC-E1", "title": "Case E thứ hai"}]}
    respx.post(ENDPOINT).mock(
        return_value=httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(trung)}}]}
        )
    )
    await generation_service.regenerate_group(get_sessionmaker(), gid, "E")

    async with get_sessionmaker()() as session:
        cases = await case_service.list_cases(session, gid)
        codes = [c.case_code for c in cases]
        assert len(codes) == len(set(codes)), f"mã case bị trùng: {codes}"


@respx.mock
async def test_chon_nhieu_bo_ngu_canh_ghep_dung_thu_tu(setup) -> None:
    """SRS FR-3.3 — một lần sinh dùng được nhiều bộ ngữ cảnh."""
    from app.models.context_preset import ContextPreset
    from app.models.user import User
    from app.services import context_service

    user_id, credential_id = setup
    respx.post(ENDPOINT).mock(
        return_value=httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(GOOD)}}]}
        )
    )

    async with get_sessionmaker()() as session:
        ids = []
        for name, body in [
            ("KT-Ngữ cảnh A", "Quy tắc phân miền theo tổ chức."),
            ("KT-Ngữ cảnh B", "Ca thi cấp chứng chỉ tự động."),
        ]:
            preset = await session.scalar(select(ContextPreset).where(ContextPreset.name == name))
            if preset is None:
                preset = ContextPreset(name=name)
                session.add(preset)
                await session.flush()
                await context_service.save_preset_version(
                    session, preset_id=preset.id, content_md=body, change_note=None, user_id=None
                )
            ids.append(preset.id)
        await session.commit()

    # Chọn theo thứ tự B trước A để kiểm chứng thứ tự được giữ, không phải thứ tự id
    chosen = [ids[1], ids[0]]
    async with get_sessionmaker()() as session:
        user = await session.get(User, user_id)
        generation = await generation_service.create(
            session,
            user,
            GenerationInput(
                screen_name="Ghép ngữ cảnh",
                ticket=None,
                context_preset_ids=chosen,
                groups=list("ABCDEFGH"),
                credential_id=credential_id,
                model="qwen",
                extra_note=None,
                document_text="Tài liệu thử.",
            ),
        )
        await session.commit()
        gid = generation.id

    async with get_sessionmaker()() as session:
        versions = await context_service.versions_for_generation(session, gid)
        assert [v.context_preset_id for v in versions] == chosen
        generation = await session.get(Generation, gid)
        prompt = await generation_service.build_prompt(session, generation)
        assert prompt.user.count("## Bộ ngữ cảnh:") == 2
        assert prompt.user.index("KT-Ngữ cảnh B") < prompt.user.index("KT-Ngữ cảnh A")
        assert "phân miền" in prompt.user and "chứng chỉ" in prompt.user


@respx.mock
async def test_khong_chon_bo_ngu_canh_nao_van_sinh_duoc(setup) -> None:
    user_id, credential_id = setup
    respx.post(ENDPOINT).mock(
        return_value=httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(GOOD)}}]}
        )
    )
    gid = await _run(user_id, credential_id)
    async with get_sessionmaker()() as session:
        from app.services import context_service

        assert await context_service.versions_for_generation(session, gid) == []
        generation = await session.get(Generation, gid)
        assert generation.status == "done"
        prompt = await generation_service.build_prompt(session, generation)
        assert "# Tri thức dự án" not in prompt.user
