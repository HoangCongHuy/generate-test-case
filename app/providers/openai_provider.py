"""OpenAI và mọi dịch vụ tương thích OpenAI (M2) — `response_format` json_schema."""

from __future__ import annotations

import json
import time
from typing import Any

import httpx

from app.providers.anthropic_provider import _error_message, _json_or_error, _ms
from app.providers.base import (
    GenerateRequest,
    HealthResult,
    LLMError,
    ModelCapabilities,
    TokenUsage,
)


def _empty_content_message(finish_reason: str | None) -> str:
    """Nói đúng cái đang xảy ra, vì hai nguyên nhân này chữa bằng hai cách khác hẳn nhau."""
    if finish_reason == "length":
        return (
            "Mô hình dùng hết hạn mức token trước khi kịp trả kết quả (finish_reason=length). "
            "Model suy luận tính cả phần nghĩ vào hạn mức đó, nên nghĩ xong là hết chỗ để "
            "viết đáp án. Rút ngắn tài liệu đầu vào, sinh theo từng nhóm, hoặc đổi sang model "
            "không suy luận."
        )
    return "Mô hình trả về nội dung rỗng."


class OpenAIProvider:
    """Dùng chung cho OpenAI thật và cho dịch vụ tương thích (Ollama, vLLM, gateway)."""

    def __init__(
        self,
        *,
        api_key: str | None,
        model: str,
        base_url: str = "https://api.openai.com/v1",
        timeout_s: int = 120,
        verify_tls: bool = True,
        supports_json_schema: bool = True,
        supports_vision: bool = True,
    ) -> None:
        self.model = model
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_s
        self._verify = verify_tls
        self.capabilities = ModelCapabilities(
            supports_vision=supports_vision,
            supports_json_schema=supports_json_schema,
            image_format="openai_image_url" if supports_vision else "none",
        )

    def _headers(self) -> dict[str, str]:
        headers = {"content-type": "application/json"}
        if self._api_key:
            headers["authorization"] = f"Bearer {self._api_key}"
        return headers

    def _messages(self, request: GenerateRequest) -> list[dict[str, Any]]:
        content: list[dict[str, Any]] = [{"type": "text", "text": request.user}]
        for image in request.images:
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{image.mime};base64,{image.data_b64}"},
                }
            )
        user_content: Any = content if request.images else request.user
        return [
            {"role": "system", "content": request.system},
            {"role": "user", "content": user_content},
        ]

    async def generate(self, request: GenerateRequest) -> tuple[dict[str, Any], TokenUsage]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": self._messages(request),
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
        }
        if self.capabilities.supports_json_schema:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "case_set",
                    "strict": False,
                    "schema": request.json_schema,
                },
            }

        async with httpx.AsyncClient(timeout=self._timeout, verify=self._verify) as client:
            response = await client.post(
                f"{self._base_url}/chat/completions", json=payload, headers=self._headers()
            )
        data = _json_or_error(response, "Nhà cung cấp")

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(
                "Phản hồi không có nội dung ở vị trí mong đợi.", raw=str(data)[:2000]
            ) from exc

        if content is None or (isinstance(content, str) and not content.strip()):
            # Gateway hay trả `content` rỗng và để chữ ở `reasoning_content` — giữ nguyên văn
            # cả phản hồi, nếu không người dùng chỉ thấy "không chứa khối JSON nào".
            raise LLMError(
                _empty_content_message(data["choices"][0].get("finish_reason")),
                raw=json.dumps(data, ensure_ascii=False)[:4000],
                http_status=response.status_code,
            )

        usage = data.get("usage") or {}
        token_usage = TokenUsage(usage.get("prompt_tokens"), usage.get("completion_tokens"))

        if isinstance(content, dict):
            return content, token_usage
        try:
            parsed = json.loads(content)
        except (TypeError, json.JSONDecodeError) as exc:
            # Không tự bóc regex ở đây — để generation_service quyết định dùng chế độ dự phòng
            raise LLMError(
                "Mô hình không trả JSON hợp lệ.", raw=str(content)[:4000], kind="not_json"
            ) from exc
        if not isinstance(parsed, dict):
            raise LLMError("Mô hình trả JSON nhưng không phải đối tượng.", raw=str(content)[:2000])
        return parsed, token_usage

    async def health_check(self) -> HealthResult:
        started = time.perf_counter()
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": "ping"}],
            "max_tokens": 16,
        }
        try:
            async with httpx.AsyncClient(timeout=min(self._timeout, 30), verify=self._verify) as c:
                response = await c.post(
                    f"{self._base_url}/chat/completions", json=payload, headers=self._headers()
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
            message="" if response.is_success else _error_message(response, "Nhà cung cấp"),
        )

    async def list_models(self) -> list[str]:
        """FR-2.7 — lấy động nếu API hỗ trợ; hỏng thì trả rỗng để giao diện cho nhập tay."""
        try:
            async with httpx.AsyncClient(timeout=15, verify=self._verify) as client:
                response = await client.get(f"{self._base_url}/models", headers=self._headers())
            if not response.is_success:
                return []
            return sorted(m.get("id", "") for m in response.json().get("data", []) if m.get("id"))
        except (httpx.HTTPError, ValueError):
            return []
