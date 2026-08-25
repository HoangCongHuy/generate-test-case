"""Bài kiểm thử KHÔNG ĐƯỢC PHÉP HỎNG số 3 (CODEBASE §10, SRS AC-F1, AC-F9).

Cả năm loại nhà cung cấp phải trả `CaseSet` hợp lệ. Dùng `respx` giả lập — không gọi API
thật, không tốn tiền, không phụ thuộc mạng.
"""

from __future__ import annotations

import json

import httpx
import pytest
import respx

from app.providers.anthropic_provider import AnthropicProvider
from app.providers.base import GenerateRequest, LLMError
from app.providers.custom_provider import CustomProvider
from app.providers.gemini_provider import GeminiProvider
from app.providers.json_coercion import extract_json, validate_caseset
from app.providers.openai_provider import OpenAIProvider
from app.schemas.case import CaseSet, caseset_json_schema

PAYLOAD = {
    "screen_name": "Sửa danh mục",
    "ticket": "VLMS-3154",
    "general_preconditions": ["Đăng nhập quản trị"],
    "skipped_groups": [{"group": "H", "reason": "Tài liệu không nêu"}],
    "error_messages": [{"field": "Đơn vị", "message": "(chưa xác định — cần đối chiếu)"}],
    "cases": [
        {
            "code": "TC-G1",
            "group": "G",
            "group_name": "Chặn phía server",
            "title": "Gửi đơn vị ngừng hoạt động",
            "precondition": "Mở màn sửa",
            "steps": ["Mở devtools", "Gửi"],
            "data": "Đơn vị ngừng hoạt động",
            "expected": "Máy chủ từ chối",
            "case_type": "abnormal",
            "priority": "Cao",
        }
    ],
}


def _request() -> GenerateRequest:
    return GenerateRequest(system="vai trò", user="tài liệu", json_schema=caseset_json_schema())


def _assert_valid(payload: dict) -> None:
    case_set = CaseSet.model_validate(payload)
    assert case_set.cases[0].code == "TC-G1"
    assert case_set.missing_required_groups() == ["E", "F"]


@respx.mock
async def test_anthropic_dung_tool_use() -> None:
    route = respx.post("https://api.anthropic.com/v1/messages").mock(
        return_value=httpx.Response(
            200,
            json={
                "content": [{"type": "tool_use", "name": "tra_ve_bo_testcase", "input": PAYLOAD}],
                "usage": {"input_tokens": 100, "output_tokens": 200},
            },
        )
    )
    provider = AnthropicProvider(api_key="sk-ant-test", model="claude-sonnet-4-5")
    payload, usage = await provider.generate(_request())
    _assert_valid(payload)
    assert usage.token_in == 100
    body = json.loads(route.calls[0].request.content)
    assert body["tool_choice"]["name"] == "tra_ve_bo_testcase"


@respx.mock
async def test_openai_dung_json_schema() -> None:
    route = respx.post("https://api.openai.com/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": json.dumps(PAYLOAD)}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 20},
            },
        )
    )
    provider = OpenAIProvider(api_key="sk-test", model="gpt-4o")
    payload, usage = await provider.generate(_request())
    _assert_valid(payload)
    assert usage.token_out == 20
    body = json.loads(route.calls[0].request.content)
    assert body["response_format"]["type"] == "json_schema"


@respx.mock
async def test_openai_noi_dung_rong_giu_nguyen_van_phan_hoi() -> None:
    """Gateway hay trả `content` rỗng và để chữ ở `reasoning_content` (FR-10.12)."""
    respx.post("https://opencode.ai/zen/go/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "", "reasoning_content": "đang nghĩ..."}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 0},
            },
        )
    )
    provider = OpenAIProvider(
        api_key="oc-test",
        model="glm-5.3",
        base_url="https://opencode.ai/zen/go/v1",
        supports_json_schema=False,
    )
    with pytest.raises(LLMError) as bat:
        await provider.generate(_request())
    assert "rỗng" in bat.value.friendly
    assert "reasoning_content" in bat.value.raw


@respx.mock
async def test_openai_het_han_muc_token_thi_noi_ro_la_het_han_muc() -> None:
    """Model suy luận tiêu hết `max_tokens` vào phần nghĩ, `content` rỗng (FR-10.12)."""
    respx.post("https://opencode.ai/zen/go/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "length",
                        "message": {"content": "", "reasoning_content": "nghĩ rất dài..."},
                    }
                ],
                "usage": {"prompt_tokens": 5000, "completion_tokens": 16000},
            },
        )
    )
    provider = OpenAIProvider(
        api_key="oc-test",
        model="deepseek-v4-flash",
        base_url="https://opencode.ai/zen/go/v1",
        supports_json_schema=False,
    )
    with pytest.raises(LLMError) as bat:
        await provider.generate(_request())
    assert "hết hạn mức token" in bat.value.friendly


@respx.mock
async def test_openai_compatible_M2_dung_base_url_nguoi_dung_nhap() -> None:
    respx.post("https://llm.noi-bo.vn/v1/chat/completions").mock(
        return_value=httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(PAYLOAD)}}]}
        )
    )
    provider = OpenAIProvider(api_key=None, model="qwen", base_url="https://llm.noi-bo.vn/v1")
    payload, _ = await provider.generate(_request())
    _assert_valid(payload)


@respx.mock
async def test_gemini_dung_response_schema() -> None:
    route = respx.post(url__regex=r".*generativelanguage.*").mock(
        return_value=httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": json.dumps(PAYLOAD)}]}}],
                "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 6},
            },
        )
    )
    provider = GeminiProvider(api_key="AIzaTest", model="gemini-2.0-flash")
    payload, usage = await provider.generate(_request())
    _assert_valid(payload)
    assert usage.token_in == 5
    body = json.loads(route.calls[0].request.content)
    assert "responseSchema" in body["generationConfig"]


@respx.mock
async def test_custom_M3_chay_theo_ho_so() -> None:
    """AC-F8 — model nội bộ dùng được mà không sửa một dòng mã nào."""
    route = respx.post("https://llm.noi-bo.vn/generate").mock(
        return_value=httpx.Response(
            200, json={"ket_qua": {"noi_dung": PAYLOAD}, "thong_ke": {"vao": 11, "ra": 22}}
        )
    )
    provider = CustomProvider(
        model="qwen-nội-bộ",
        endpoint_url="https://llm.noi-bo.vn/generate",
        template={"model": "{{model}}", "prompt": "{{system}}\n{{user}}"},
        response_path="$.ket_qua.noi_dung",
        usage_paths={"token_in": "$.thong_ke.vao", "token_out": "$.thong_ke.ra"},
    )
    payload, usage = await provider.generate(_request())
    _assert_valid(payload)
    assert (usage.token_in, usage.token_out) == (11, 22)
    body = json.loads(route.calls[0].request.content)
    assert body["model"] == "qwen-nội-bộ"
    assert "{{" not in json.dumps(body)  # đã thay hết biến


@respx.mock
async def test_ho_so_khong_ep_duoc_json_thi_dung_che_do_du_phong() -> None:
    """AC-F9 — FR-10.6."""
    respx.post("https://llm.noi-bo.vn/generate").mock(
        return_value=httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": f"Đây là kết quả:\n```json\n{json.dumps(PAYLOAD)}\n```"
                        }
                    }
                ]
            },
        )
    )
    provider = CustomProvider(
        model="qwen", endpoint_url="https://llm.noi-bo.vn/generate", template={"x": "{{user}}"}
    )
    with pytest.raises(LLMError) as exc:
        await provider.generate(_request())
    assert exc.value.kind == "text_payload"
    # generation_service chạy chế độ dự phòng trên `raw`
    _assert_valid(extract_json(exc.value.raw))
    assert isinstance(validate_caseset(extract_json(exc.value.raw)), CaseSet)


@respx.mock
async def test_giu_nguyen_van_thong_bao_loi_goc() -> None:
    """FR-10.12 — không nuốt lỗi, không thay bằng câu chung chung."""
    respx.post("https://llm.noi-bo.vn/generate").mock(
        return_value=httpx.Response(400, text='{"error":"model qwen-x khong ton tai tren node 3"}')
    )
    provider = CustomProvider(
        model="qwen-x", endpoint_url="https://llm.noi-bo.vn/generate", template={"x": "{{user}}"}
    )
    with pytest.raises(LLMError) as exc:
        await provider.generate(_request())
    assert "khong ton tai tren node 3" in exc.value.raw
    assert exc.value.http_status == 400


@respx.mock
async def test_duong_dan_ket_qua_sai_bao_loi_du_de_tu_sua() -> None:
    respx.post("https://llm.noi-bo.vn/generate").mock(
        return_value=httpx.Response(200, json={"data": {"text": "xin chào"}})
    )
    provider = CustomProvider(
        model="qwen",
        endpoint_url="https://llm.noi-bo.vn/generate",
        template={"x": "{{user}}"},
        response_path="$.ket_qua.noi_dung",
    )
    with pytest.raises(LLMError) as exc:
        await provider.generate(_request())
    assert exc.value.kind == "response_path"
    assert "khoá có ở mức này" in str(exc.value) or "Các khoá" in str(exc.value)


@respx.mock
async def test_loi_het_han_muc_hien_bang_tieng_viet() -> None:
    """SRS FR-5.11."""
    respx.post("https://api.openai.com/v1/chat/completions").mock(
        return_value=httpx.Response(429, text='{"error":{"message":"rate limit"}}')
    )
    provider = OpenAIProvider(api_key="sk-test", model="gpt-4o")
    with pytest.raises(LLMError) as exc:
        await provider.generate(_request())
    assert "hết hạn mức" in exc.value.friendly
    assert "rate limit" in exc.value.raw  # nguyên văn vẫn còn ở phần chi tiết


@respx.mock
async def test_opencode_go_di_qua_chat_completions() -> None:
    """Gateway OpenCode Go: cùng lớp `OpenAIProvider`, chỉ khác base URL."""
    route = respx.post("https://opencode.ai/zen/go/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": json.dumps(PAYLOAD)}}],
                "usage": {"prompt_tokens": 30, "completion_tokens": 40},
            },
        )
    )
    provider = OpenAIProvider(
        api_key="oc-test", model="deepseek-v4-pro", base_url="https://opencode.ai/zen/go/v1"
    )
    payload, usage = await provider.generate(_request())
    _assert_valid(payload)
    assert usage.token_out == 40
    assert route.calls[0].request.headers["authorization"] == "Bearer oc-test"


@respx.mock
async def test_opencode_zen_claude_dung_messages_nhung_xac_thuc_bearer() -> None:
    """Zen nói giao thức Messages của Anthropic nhưng nhận key kiểu OpenAI."""
    route = respx.post("https://opencode.ai/zen/v1/messages").mock(
        return_value=httpx.Response(
            200,
            json={
                "content": [{"type": "tool_use", "name": "tra_ve_bo_testcase", "input": PAYLOAD}],
                "usage": {"input_tokens": 7, "output_tokens": 8},
            },
        )
    )
    provider = AnthropicProvider(
        api_key="oc-test",
        model="claude-sonnet-5",
        base_url="https://opencode.ai/zen",
        auth_style="bearer",
    )
    payload, usage = await provider.generate(_request())
    _assert_valid(payload)
    assert usage.token_in == 7
    headers = route.calls[0].request.headers
    assert headers["authorization"] == "Bearer oc-test"
    assert "x-api-key" not in headers
