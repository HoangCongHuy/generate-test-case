"""Phân quyền, CSRF và luồng sinh ở tầng web (SRS AC-S3, NFR-S5, NFR-S8).

Dùng CSDL thật (Postgres) như CI — bản di trú hỏng phải bị bắt ở đây.
"""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete

from app.db import get_sessionmaker
from app.main import app
from app.models.generation import Generation
from app.services import auth_service


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def users():
    """Hai tài khoản để kiểm tra A không đọc được dữ liệu của B."""
    async with get_sessionmaker()() as session:
        created = []
        for name in ("kiemthu_a", "kiemthu_b"):
            found = await auth_service.find_by_username(session, name)
            if found is None:
                found = await auth_service.create_user(
                    session,
                    username=name,
                    full_name=name.upper(),
                    password="matkhau123",
                    must_change_password=False,
                )
            created.append(found)
        await session.commit()
        return created


async def _login(client: AsyncClient, username: str) -> None:
    page = await client.get("/login")
    token = page.text.split('name="csrf_token" value="')[1].split('"')[0]
    response = await client.post(
        "/login",
        data={"csrf_token": token, "username": username, "password": "matkhau123"},
    )
    assert response.status_code == 303


async def test_moi_trang_deu_yeu_cau_dang_nhap(client) -> None:
    """SRS FR-1.8."""
    for path in ("/", "/history", "/settings", "/profiles", "/admin/users"):
        response = await client.get(path)
        assert response.status_code == 303
        assert response.headers["location"] == "/login"


async def test_nguoi_dung_thuong_khong_vao_duoc_man_quan_tri(client, users) -> None:
    """NFR-S8 — kiểm tra ở tầng server, không chỉ ẩn mục menu."""
    await _login(client, "kiemthu_a")
    response = await client.get("/admin/users")
    assert response.status_code == 403
    assert "không có quyền" in response.text.lower()


async def test_thieu_csrf_thi_bi_tu_choi(client, users) -> None:
    """SRS NFR-S5."""
    await _login(client, "kiemthu_a")
    response = await client.post("/credentials", data={"label": "x", "profile_id": 1})
    assert response.status_code == 403


async def test_dang_nhap_sai_khong_tiet_lo_tai_khoan_nao_ton_tai(client, users) -> None:
    page = await client.get("/login")
    token = page.text.split('name="csrf_token" value="')[1].split('"')[0]
    sai_mat_khau = await client.post(
        "/login", data={"csrf_token": token, "username": "kiemthu_a", "password": "sai"}
    )
    khong_ton_tai = await client.post(
        "/login", data={"csrf_token": token, "username": "khong_co_that", "password": "sai"}
    )
    assert "không đúng" in sai_mat_khau.text
    assert "không đúng" in khong_ton_tai.text


async def test_A_khong_mo_duoc_lan_sinh_cua_B(client, users) -> None:
    """SRS AC-S3 — thử gọi thẳng API."""
    user_a, user_b = users
    async with get_sessionmaker()() as session:
        generation = Generation(
            user_id=user_b.id,
            screen_name="Riêng của B",
            status="done",
            provider_snapshot={},
            model="x",
        )
        session.add(generation)
        await session.commit()
        gid = generation.id

    await _login(client, "kiemthu_a")
    for path in (f"/generations/{gid}", f"/generations/{gid}/grid", f"/generations/{gid}/export"):
        response = await client.get(path)
        assert response.status_code == 404, path
        assert "Riêng của B" not in response.text

    async with get_sessionmaker()() as session:
        await session.execute(delete(Generation).where(Generation.id == gid))
        await session.commit()


async def test_healthz_khong_can_dang_nhap(client) -> None:
    response = await client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_trang_loi_hien_ma_tra_cuu(client, users) -> None:
    """CODEBASE §7.4 — không có mã này thì cơ chế truy vết log vô dụng."""
    await _login(client, "kiemthu_a")
    response = await client.get("/generations/99999999")
    assert response.status_code == 404
    assert "Mã tra cứu" in response.text
    assert response.headers.get("X-Request-ID")
