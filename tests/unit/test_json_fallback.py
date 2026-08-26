"""Chế độ dự phòng khi hồ sơ không ép được JSON (SRS FR-10.6, FR-5.3).

Gateway kiểu OpenCode Go từ chối `response_format`, nên hồ sơ phải tắt cờ ép JSON. Khi đó
lược đồ chỉ còn một đường đi duy nhất là prompt, và phản hồi không có JSON phải được thử
lại một lần rồi mới chịu thua — kèm nguyên văn để người dùng đọc được.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.prompt.builder import BuiltPrompt
from app.providers.base import LLMError, ModelCapabilities
from app.services import generation_service

PAYLOAD = {
    "screen_name": "Sửa danh mục",
    "cases": [
        {
            "code": "TC-E1",
            "group": "E",
            "title": "Lưu hợp lệ",
            "expected": "Lưu thành công",
        }
    ],
}


def _prompt() -> BuiltPrompt:
    return BuiltPrompt(system="hệ thống", user="# Việc cần làm\n\nSinh case", input_chars=10)


def _generation() -> SimpleNamespace:
    return SimpleNamespace(
        provider_snapshot={"kind": "builtin"},
        model="glm-5.3",
        screen_name="Sửa danh mục",
        ticket=None,
        style_profile="default",
    )


class _FakeProvider:
    """Trả lần lượt các phản hồi đã dựng sẵn; ghi lại prompt của từng lần gọi."""

    def __init__(self, *responses) -> None:
        self._responses = list(responses)
        self.prompts: list[str] = []

    async def generate(self, request):
        self.prompts.append(request.user)
        result = self._responses.pop(0)
        if isinstance(result, Exception):
            raise result
        from app.providers.base import TokenUsage

        return result, TokenUsage(1, 2)


def test_ho_so_khong_ep_duoc_json_thi_luoc_do_di_bang_prompt() -> None:
    """`system.md` nói "đúng lược đồ được cung cấp" — phải có chỗ cung cấp thật."""
    off = generation_service._build_request(
        _prompt(), ModelCapabilities(supports_json_schema=False), []
    )
    assert "Định dạng đầu ra bắt buộc" in off.user
    assert '"screen_name"' in off.user

    on = generation_service._build_request(
        _prompt(), ModelCapabilities(supports_json_schema=True), []
    )
    assert on.user == _prompt().user  # kênh riêng của nhà cung cấp lo, prompt giữ nguyên


async def test_phan_hoi_khong_co_json_thi_thu_lai_mot_lan() -> None:
    provider = _FakeProvider(
        LLMError(
            "Mô hình không trả JSON hợp lệ.",
            raw="Xin lỗi, tôi cần thêm thông tin.",
            kind="not_json",
        ),
        PAYLOAD,
    )
    case_set, _, attempts = await generation_service._call_with_retry(
        provider,
        generation_service._build_request(
            _prompt(), ModelCapabilities(supports_json_schema=False), []
        ),
        _generation(),
    )
    assert attempts == 2
    assert case_set.cases[0].code == "TC-E1"
    assert "không chứa đối tượng JSON nào" in provider.prompts[1]


async def test_hai_lan_deu_khong_co_json_thi_bao_kem_nguyen_van() -> None:
    """Trước đây `ValueError` lọt ra ngoài, người dùng mất luôn nguyên văn phản hồi."""
    tra_loi_van_xuoi = "Tôi không thể tạo testcase vì tài liệu quá ngắn."
    provider = _FakeProvider(
        LLMError("Mô hình không trả JSON hợp lệ.", raw=tra_loi_van_xuoi, kind="not_json"),
        LLMError("Mô hình không trả JSON hợp lệ.", raw=tra_loi_van_xuoi, kind="not_json"),
    )
    with pytest.raises(LLMError) as bat:
        await generation_service._call_with_retry(
            provider,
            generation_service._build_request(
                _prompt(), ModelCapabilities(supports_json_schema=False), []
            ),
            _generation(),
        )
    assert bat.value.kind == "not_json"
    assert bat.value.raw == tra_loi_van_xuoi


def test_luoc_do_trong_prompt_van_la_json_doc_duoc() -> None:
    from app.prompt import builder

    text = builder.json_only_instruction(
        {"type": "object", "properties": {"a": {"type": "string"}}}
    )
    khoi = text.split("```json\n")[1].split("\n```")[0]
    assert json.loads(khoi)["type"] == "object"


def test_han_muc_token_lay_theo_ho_so() -> None:
    """Model suy luận tiêu cả phần nghĩ vào `max_tokens`, nên trần phải sửa được (FR-10.6)."""
    request = generation_service._build_request(
        _prompt(), ModelCapabilities(supports_json_schema=True), [], 32000
    )
    assert request.max_tokens == 32000
