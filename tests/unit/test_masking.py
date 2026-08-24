"""Bài kiểm thử KHÔNG ĐƯỢC PHÉP HỎNG số 2 (CODEBASE §10, SRS AC-S1)."""

from __future__ import annotations

from app.logging.processors import make_truncator, mask_secrets
from app.security.masking import mask_mapping, mask_text

SECRETS = [
    "sk-proj-abcdefghijklmnop123456",
    "sk-ant-api03-xYz9876543210abcdef",
    "AIzaSyD-1234567890abcdefghijklmnopqrs",
    "ghp_abcdefghijklmnopqrstuvwxyz0123",
]


def test_khong_con_key_trong_chuoi_tu_do() -> None:
    for secret in SECRETS:
        masked = mask_text(f"Gọi API thất bại với key {secret} rồi dừng")
        assert secret not in masked, f"còn lộ: {secret}"
        assert "…" in masked


def test_che_theo_ten_truong() -> None:
    data = mask_mapping(
        {
            "api_key": "sk-proj-abcdefghijklmnop123456",
            "authorization": "Bearer sk-ant-api03-xYz9876543210abcdef",
            "password": "matkhau-that",
            "screen_name": "Sửa danh mục",
        }
    )
    assert data["api_key"] == "…3456"
    assert "sk-ant" not in str(data["authorization"])
    assert data["password"] != "matkhau-that"
    assert data["screen_name"] == "Sửa danh mục"  # dữ liệu thường không bị đụng


def test_che_long_nhau() -> None:
    data = mask_mapping({"profile": {"headers": [{"name": "X-Key", "value": SECRETS[0]}]}})
    assert SECRETS[0] not in str(data)


def test_bo_xu_ly_log_che_truoc_khi_ghi() -> None:
    event = mask_secrets(None, "", {"event": "llm_call", "api_key": SECRETS[1]})
    assert SECRETS[1] not in str(event)


def test_cat_truong_dai_khong_nuot_ca_tai_lieu() -> None:
    """Không có bộ cắt thì một lần lỡ tay là toàn văn tài liệu nằm trong log."""
    document = "Tài liệu nghiệp vụ rất dài. " * 200
    out = make_truncator(500)(None, "", {"prompt": document})
    assert len(out["prompt"]) < len(document)
    assert "cắt" in out["prompt"]
