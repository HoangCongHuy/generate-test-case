"""Bài kiểm thử KHÔNG ĐƯỢC PHÉP HỎNG số 1 (CODEBASE §10, SRS AC-S4)."""

from __future__ import annotations

import pytest

from app.providers.url_guard import HostRule, UrlBlocked, check_url

ALLOWED = [HostRule("api.anthropic.com", "domain"), HostRule("*.noi-bo.vn", "domain")]


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8000/v1",
        "http://127.0.0.53/v1",
        "http://169.254.169.254/latest/meta-data",  # metadata máy ảo đám mây
        "http://[::1]:8000/v1",
        "http://localhost:8000/v1",
    ],
)
def test_chan_dia_chi_noi_bo(url: str) -> None:
    with pytest.raises(UrlBlocked):
        check_url(url, ALLOWED)


@pytest.mark.parametrize(
    "url", ["http://10.0.0.5/v1", "http://192.168.1.10/v1", "http://172.16.0.9/v1"]
)
def test_chan_mang_rieng_chua_khai_bao(url: str) -> None:
    with pytest.raises(UrlBlocked):
        check_url(url, ALLOWED)


def test_chan_mien_ngoai_danh_sach() -> None:
    with pytest.raises(UrlBlocked) as exc:
        check_url("https://example.com/v1", ALLOWED)
    assert "danh sách miền" in str(exc.value)


def test_chan_giao_thuc_la() -> None:
    with pytest.raises(UrlBlocked):
        check_url("file:///etc/passwd", ALLOWED)
    with pytest.raises(UrlBlocked):
        check_url("gopher://evil/", ALLOWED)


def test_cho_qua_mien_hop_le() -> None:
    assert check_url("https://api.anthropic.com/v1/messages", ALLOWED) == "api.anthropic.com"


def test_khop_ky_tu_dai_dien() -> None:
    """`*.noi-bo.vn` phải khớp tên miền con nhưng không khớp tên miền khác."""
    rules = [HostRule("*.evil.test", "domain")]
    with pytest.raises(UrlBlocked):
        check_url("https://notevil.test/v1", rules)


def test_dai_cidr_da_khai_bao_thi_cho_qua() -> None:
    rules = ALLOWED + [HostRule("127.0.0.0/8", "cidr")]
    assert check_url("http://127.0.0.1:8123/v1", rules) == "127.0.0.1"
