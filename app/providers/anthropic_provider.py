"""Anthropic (Claude) — ép cấu trúc bằng cơ chế tool use (SRS §6.4)."""

from __future__ import annotations

import time
from typing import Any, Literal

import httpx

from app.providers.base import (
    GenerateRequest,
    HealthResult,
    LLMError,
    ModelCapabilities,
    TokenUsage,
)

API_VERSION = "2023-06-01"
TOOL_NAME = "tra_ve_bo_testcase"


class AnthropicProvider:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str = "https://api.anthropic.com",
        timeout_s: int = 120,
        verify_tls: bool = True,
        auth_style: Literal["x-api-key", "bearer"] = "x-api-key",
    ) -> None:
        self.model = model
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_s
        self._verify = verify_tls
        self._auth_style = auth_style
        self.capabilities = ModelCapabilities(
            supports_vision=True, supports_json_schema=True, image_format="anthropic_base64"
        )

    def _headers(self) -> dict[str, str]:
        headers = {"anthropic-version": API_VERSION, "content-type": "application/json"}
        if self._auth_style == "bearer":
            headers["authorization"] = f"Bearer {self._api_key}"
        else:
            headers["x-api-key"] = self._api_key
        return headers

    def _content(self, request: GenerateRequest) -> list[dict[str, Any]]:
        blocks: list[dict[str, Any]] = []
        for image in request.images:
            blocks.append(
                {
                    "type": "image",
                    "source": {"type": "base64", "media_type": image.mime, "data": image.data_b64},
                }
            )
        blocks.append({"type": "text", "text": request.user})
        return blocks

    async def generate(self, request: GenerateRequest) -> tuple[dict[str, Any], TokenUsage]:
        payload = {
            "model": self.model,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "system": request.system,
            "messages": [{"role": "user", "content": self._content(request)}],
            "tools": [
                {
                    "name": TOOL_NAME,
                    "description": "Trả về bộ testcase đúng lược đồ đã cho.",
                    "input_schema": request.json_schema,
                }
            ],
            "tool_choice": {"type": "tool", "name": TOOL_NAME},
        }
        async with httpx.AsyncClient(timeout=self._timeout, verify=self._verify) as client:
            response = await client.post(
                f"{self._base_url}/v1/messages", json=payload, headers=self._headers()
            )
        data = _json_or_error(response, "Anthropic")

        for block in data.get("content", []):
            if block.get("type") == "tool_use" and block.get("name") == TOOL_NAME:
                usage = data.get("usage", {})
                return block.get("input", {}), TokenUsage(
                    usage.get("input_tokens"), usage.get("output_tokens")
                )
        raise LLMError(
            "Mô hình không trả về kết quả theo công cụ đã yêu cầu.",
            raw=str(data)[:2000],
            http_status=response.status_code,
        )

    async def list_models(self) -> list[str]:
        """FR-2.7 — lấy động từ nhà cung cấp; hỏng thì trả rỗng để dùng danh sách dự phòng."""
        try:
            async with httpx.AsyncClient(timeout=15, verify=self._verify) as client:
                response = await client.get(
                    f"{self._base_url}/v1/models?limit=100", headers=self._headers()
                )
            if not response.is_success:
                return []
            return sorted(m.get("id", "") for m in response.json().get("data", []) if m.get("id"))
        except (httpx.HTTPError, ValueError):
            return []

    async def health_check(self) -> HealthResult:
        started = time.perf_counter()
        payload = {
            "model": self.model,
            "max_tokens": 16,
            "messages": [{"role": "user", "content": "ping"}],
        }
        try:
            async with httpx.AsyncClient(timeout=min(self._timeout, 30), verify=self._verify) as c:
                response = await c.post(
                    f"{self._base_url}/v1/messages", json=payload, headers=self._headers()
                )
        except httpx.HTTPError as exc:
            return HealthResult(
                ok=False, duration_ms=_ms(started), message=f"Không kết nối được: {exc}"
            )
        return HealthResult(
            ok=response.is_success,
            http_status=response.status_code,
            duration_ms=_ms(started),
            body_excerpt=response.text[:2000],
            message="" if response.is_success else _error_message(response, "Anthropic"),
        )


def _ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


def _error_message(response: httpx.Response, provider: str) -> str:
    """Câu tiếng Việt theo mã lỗi; nguyên văn giữ ở `raw` (SRS FR-5.11)."""
    mapping = {
        401: "API key không được chấp nhận. Kiểm tra lại key ở Cài đặt của tôi.",
        403: "Key không có quyền dùng mô hình này.",
        404: "Mô hình không tồn tại ở nhà cung cấp này. Chọn lại model.",
        429: "Nhà cung cấp báo đã hết hạn mức. Thử lại sau, hoặc đổi sang bộ kết nối khác.",
    }
    if response.status_code in mapping:
        return mapping[response.status_code]
    if response.status_code >= 500:
        return f"{provider} đang gặp sự cố (HTTP {response.status_code}). Thử lại sau."
    return f"{provider} trả về lỗi HTTP {response.status_code}."


def _json_or_error(response: httpx.Response, provider: str) -> dict[str, Any]:
    if not response.is_success:
        raise LLMError(
            _error_message(response, provider),
            raw=response.text[:4000],
            http_status=response.status_code,
        )
    try:
        return response.json()
    except ValueError as exc:
        raise LLMError(
            f"{provider} trả về nội dung không phải JSON.", raw=response.text[:2000]
        ) from exc
