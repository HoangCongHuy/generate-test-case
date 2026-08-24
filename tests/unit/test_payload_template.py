"""Mẫu payload — chỉ thay biến, không thực thi mã (SRS FR-10.3, NFR-S10)."""

from __future__ import annotations

import pytest

from app.providers.json_path import JsonPathError, extract
from app.providers.payload_template import TemplateError, render, validate_template

VALUES = {
    "model": "qwen",
    "system": "vai trò",
    "user": "tài liệu",
    "max_tokens": 16000,
    "temperature": 0.2,
    "json_schema": {"type": "object"},
    "images": [{"mime": "image/jpeg", "data": "abc"}],
}


def test_bien_don_le_giu_nguyen_kieu() -> None:
    out = render({"max_tokens": "{{max_tokens}}", "schema": "{{json_schema}}"}, VALUES)
    assert out["max_tokens"] == 16000
    assert out["schema"] == {"type": "object"}


def test_bien_lan_trong_van_ban_thi_ghep_chuoi() -> None:
    out = render({"prompt": "{{system}}\n---\n{{user}}"}, VALUES)
    assert out["prompt"] == "vai trò\n---\ntài liệu"


def test_khong_thuc_thi_ma_trong_mau() -> None:
    """Chuỗi giống mã phải được giữ nguyên, không diễn giải."""
    doc = {"x": "{{ 1+1 }}", "y": "${jndi:ldap://evil}", "z": "{{__import__('os')}}"}
    out = render(doc, VALUES)
    assert out["x"] == "{{ 1+1 }}"
    assert out["y"] == "${jndi:ldap://evil}"
    assert out["z"] == "{{__import__('os')}}"


def test_bien_khong_hop_le_bi_chan_khi_luu() -> None:
    with pytest.raises(TemplateError) as exc:
        validate_template({"a": "{{secret_key}}"})
    assert "secret_key" in str(exc.value)


def test_mau_long_nhau_van_thay_dung() -> None:
    out = render({"a": [{"b": {"c": "{{model}}"}}]}, VALUES)
    assert out["a"][0]["b"]["c"] == "qwen"


def test_json_path_bao_loi_du_de_tu_sua() -> None:
    with pytest.raises(JsonPathError) as exc:
        extract({"choices": [{"message": {}}]}, "$.choices[0].message.content")
    assert "content" in str(exc.value)


def test_json_path_lay_dung_gia_tri() -> None:
    data = {"a": [{"b": [10, 20]}]}
    assert extract(data, "$.a[0].b[1]") == 20
    assert extract(data, "") == data
