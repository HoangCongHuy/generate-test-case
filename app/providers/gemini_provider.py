"""Google Gemini — ép cấu trúc bằng `responseSchema` (SRS §6.4)."""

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

BASE = "https://generativelanguage.googleapis.com/v1beta"

# Gemini không chấp nhận vài từ khoá của JSON Schema
_STRIPPED_KEYS = {"additionalProperties", "$schema", "title", "default", "examples", "const"}


def _clean_schema(node: Any) -> Any:
    if isinstance(node, dict):
        out = {k: _clean_schema(v) for k, v in node.items() if k not in _STRIPPED_KEYS}
        if "anyOf" in out:  # Gemini không hỗ trợ anyOf → lấy nhánh không phải null
            branches = [b for b in out.pop("anyOf") if b.get("type") != "null"]
            if branches:
                out = {**branches[0], **out}
                out["nullable"] = True
        return out
    if isinstance(node, list):
        return [_clean_schema(v) for v in node]
    return node


class GeminiProvider:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str = BASE,
        timeout_s: int = 120,
        verify_tls: bool = True,
    ) -> None:
        self.model = model
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_s
        self._verify = verify_tls
        self.capabilities = ModelCapabilities(
            supports_vision=True, supports_json_schema=True, image_format="gemini_inline_data"
        )

    def _url(self, action: str) -> str:
        return f"{self._base_url}/models/{self.model}:{action}?key={self._api_key}"

    async def generate(self, request: GenerateRequest) -> tuple[dict[str, Any], TokenUsage]:
        parts: list[dict[str, Any]] = [{"text": request.user}]
        for image in request.images:
            parts.append({"inline_data": {"mime_type": image.mime, "data": image.data_b64}})

        payload = {
            "systemInstruction": {"parts": [{"text": request.system}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "temperature": request.temperature,
                "maxOutputTokens": request.max_tokens,
                "responseMimeType": "application/json",
                "responseSchema": _clean_schema(request.json_schema),
            },
        }
        async with httpx.AsyncClient(timeout=self._timeout, verify=self._verify) as client:
            response = await client.post(self._url("generateContent"), json=payload)
        data = _json_or_error(response, "Gemini")

        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("Gemini không trả về nội dung.", raw=str(data)[:2000]) from exc

        usage = data.get("usageMetadata") or {}
        token_usage = TokenUsage(usage.get("promptTokenCount"), usage.get("candidatesTokenCount"))
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise LLMError(
                "Gemini trả JSON không hợp lệ.", raw=text[:4000], kind="not_json"
            ) from exc
        return parsed, token_usage

    async def list_models(self) -> list[str]:
        """FR-2.7 — chỉ giữ model có `generateContent`; bỏ tiền tố `models/`."""
        try:
            async with httpx.AsyncClient(timeout=15, verify=self._verify) as client:
                response = await client.get(f"{self._base_url}/models?key={self._api_key}")
            if not response.is_success:
                return []
            names = []
            for item in response.json().get("models", []):
                methods = item.get("supportedGenerationMethods") or []
                name = str(item.get("name", ""))
                if name and (not methods or "generateContent" in methods):
                    names.append(name.removeprefix("models/"))
            return sorted(set(names))
        except (httpx.HTTPError, ValueError):
            return []

    async def health_check(self) -> HealthResult:
        started = time.perf_counter()
        payload = {"contents": [{"role": "user", "parts": [{"text": "ping"}]}]}
        try:
            async with httpx.AsyncClient(timeout=min(self._timeout, 30), verify=self._verify) as c:
                response = await c.post(self._url("generateContent"), json=payload)
        except httpx.HTTPError as exc:
            return HealthResult(
                ok=False, duration_ms=_ms(started), message=f"Không kết nối được: {exc}"
            )
        return HealthResult(
            ok=response.is_success,
            http_status=response.status_code,
            duration_ms=_ms(started),
            body_excerpt=response.text[:2000],
            message="" if response.is_success else _error_message(response, "Gemini"),
        )
