"""M3 — điểm cuối tuỳ chỉnh, chạy hoàn toàn theo hồ sơ người dùng khai báo (FR-10).

Đây là lớp cho phép gọi model nội bộ **mà không sửa một dòng mã nào** (AC-F8).
"""

from __future__ import annotations

import time
from typing import Any

import httpx

from app.providers import payload_template
from app.providers.base import (
    GenerateRequest,
    HealthResult,
    LLMError,
    ModelCapabilities,
    TokenUsage,
)
from app.providers.json_path import JsonPathError, extract


class CustomProvider:
    def __init__(
        self,
        *,
        model: str,
        endpoint_url: str,
        http_method: str = "POST",
        headers: list[dict[str, Any]] | None = None,
        auth_mode: str = "none",
        auth_param_name: str | None = None,
        api_key: str | None = None,
        template: dict[str, Any] | None = None,
        response_path: str = "$.choices[0].message.content",
        usage_paths: dict[str, str] | None = None,
        capabilities: ModelCapabilities | None = None,
        timeout_s: int = 120,
        verify_tls: bool = True,
    ) -> None:
        self.model = model
        self._url = endpoint_url
        self._method = http_method.upper()
        self._headers_spec = headers or []
        self._auth_mode = auth_mode
        self._auth_param = auth_param_name
        self._api_key = api_key
        self._template = template or {}
        self._response_path = response_path
        self._usage_paths = usage_paths or {}
        self._timeout = timeout_s
        self._verify = verify_tls
        self.capabilities = capabilities or ModelCapabilities()

    # -- dựng request ------------------------------------------------------
    def _headers(self) -> dict[str, str]:
        headers = {"content-type": "application/json"}
        for item in self._headers_spec:
            name, value = item.get("name"), item.get("value")
            if name:
                headers[str(name)] = str(value or "")
        if self._api_key:
            if self._auth_mode == "bearer":
                headers["authorization"] = f"Bearer {self._api_key}"
            elif self._auth_mode == "header" and self._auth_param:
                headers[self._auth_param] = self._api_key
        return headers

    def _params(self) -> dict[str, str]:
        if self._auth_mode == "query" and self._auth_param and self._api_key:
            return {self._auth_param: self._api_key}
        return {}

    def _payload(self, request: GenerateRequest) -> Any:
        images = [{"mime": image.mime, "data": image.data_b64} for image in request.images]
        return payload_template.render(
            self._template,
            {
                "model": self.model,
                "system": request.system,
                "user": request.user,
                "json_schema": request.json_schema,
                "images": images,
                "max_tokens": request.max_tokens,
                "temperature": request.temperature,
            },
        )

    async def _send(self, payload: Any, timeout: int) -> httpx.Response:
        async with httpx.AsyncClient(
            timeout=timeout, verify=self._verify, follow_redirects=False
        ) as client:
            if self._method == "GET":
                return await client.get(self._url, headers=self._headers(), params=self._params())
            return await client.post(
                self._url, json=payload, headers=self._headers(), params=self._params()
            )

    # -- giao thức LLMProvider --------------------------------------------
    async def generate(self, request: GenerateRequest) -> tuple[dict[str, Any], TokenUsage]:
        try:
            response = await self._send(self._payload(request), self._timeout)
        except httpx.HTTPError as exc:
            raise LLMError(
                "Không gọi được điểm cuối đã khai báo. Kiểm tra URL và mạng nội bộ.",
                raw=str(exc),
                kind="transport",
            ) from exc

        if not response.is_success:
            raise LLMError(
                f"Điểm cuối trả về lỗi HTTP {response.status_code}.",
                raw=response.text[:4000],  # nguyên văn — không nuốt lỗi (FR-10.12)
                http_status=response.status_code,
            )
        try:
            data = response.json()
        except ValueError as exc:
            raise LLMError("Điểm cuối không trả về JSON.", raw=response.text[:2000]) from exc

        try:
            content = extract(data, self._response_path)
        except JsonPathError as exc:
            raise LLMError(
                f"Không lấy được kết quả theo đường dẫn '{self._response_path}'. {exc}",
                raw=response.text[:4000],
                kind="response_path",
            ) from exc

        usage = TokenUsage(
            _try_int(data, self._usage_paths.get("token_in")),
            _try_int(data, self._usage_paths.get("token_out")),
        )
        if isinstance(content, dict):
            return content, usage
        # Chuỗi: để generation_service chạy chế độ ép JSON dự phòng (FR-10.6)
        raise LLMError(str(content), raw=str(content)[:8000], kind="text_payload")

    async def health_check(self) -> HealthResult:
        started = time.perf_counter()
        probe = GenerateRequest(
            system="Bạn là trợ lý kiểm thử.",
            user="Trả lời đúng một câu chào ngắn.",
            json_schema={"type": "object"},
            max_tokens=32,
        )
        try:
            response = await self._send(self._payload(probe), min(self._timeout, 30))
        except httpx.HTTPError as exc:
            return HealthResult(
                ok=False,
                duration_ms=_elapsed_ms(started),
                message=f"Không kết nối được tới điểm cuối: {exc}",
            )

        duration = _elapsed_ms(started)
        body = response.text[:2000]
        if not response.is_success:
            return HealthResult(
                ok=False,
                http_status=response.status_code,
                duration_ms=duration,
                body_excerpt=body,
                message=f"Điểm cuối trả về HTTP {response.status_code}.",
            )
        try:
            extracted = extract(response.json(), self._response_path)
            return HealthResult(
                ok=True,
                http_status=response.status_code,
                duration_ms=duration,
                body_excerpt=body,
                extracted_value=str(extracted)[:500],
                message="",
            )
        except (ValueError, JsonPathError) as exc:
            return HealthResult(
                ok=False,
                http_status=response.status_code,
                duration_ms=duration,
                body_excerpt=body,
                message=f"Gọi được nhưng không trích được kết quả: {exc}",
            )


def _elapsed_ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


def _try_int(data: Any, path: str | None) -> int | None:
    if not path:
        return None
    try:
        value = extract(data, path)
        return int(value) if value is not None else None
    except (JsonPathError, TypeError, ValueError):
        return None
