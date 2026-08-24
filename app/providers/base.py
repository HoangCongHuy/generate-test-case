"""⭐ Cổng duy nhất ra mô hình (CODEBASE §4.2, SRS RB-07).

Thêm một nhà cung cấp = thêm một file trong gói này. Không sửa phần dựng prompt,
không sửa phần xuất Excel.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, runtime_checkable

ImageFormat = Literal["openai_image_url", "anthropic_base64", "gemini_inline_data", "none"]


@dataclass(slots=True)
class ImageBlock:
    """Một ảnh đính kèm, đã chuẩn hoá và mã hoá base64."""

    data_b64: str
    mime: str = "image/png"
    name: str = ""


@dataclass(slots=True)
class ModelCapabilities:
    supports_vision: bool = False
    supports_json_schema: bool = False
    image_format: ImageFormat = "none"


@dataclass(slots=True)
class TokenUsage:
    token_in: int | None = None
    token_out: int | None = None


@dataclass(slots=True)
class HealthResult:
    """Kết quả "Kiểm tra kết nối" — phải đủ để người dùng tự sửa cấu hình (FR-10.7)."""

    ok: bool
    http_status: int | None = None
    duration_ms: int = 0
    body_excerpt: str = ""
    extracted_value: str | None = None
    message: str = ""


class LLMError(RuntimeError):
    """Lỗi từ nhà cung cấp. **Giữ nguyên văn thông báo gốc** (FR-10.12).

    `friendly` là câu tiếng Việt cho người dùng; `raw` là nguyên văn để dev đọc.
    """

    def __init__(
        self,
        friendly: str,
        *,
        raw: str = "",
        http_status: int | None = None,
        kind: str = "provider_error",
    ) -> None:
        super().__init__(friendly)
        self.friendly = friendly
        self.raw = raw
        self.http_status = http_status
        self.kind = kind


class SchemaValidationError(LLMError):
    """Mô hình trả JSON không đúng lược đồ `CaseSet` (FR-5.3)."""

    def __init__(self, friendly: str, *, raw: str = "", error_path: str = "") -> None:
        super().__init__(friendly, raw=raw, kind="schema_invalid")
        self.error_path = error_path


@dataclass(slots=True)
class GenerateRequest:
    system: str
    user: str
    json_schema: dict[str, Any]
    images: list[ImageBlock] = field(default_factory=list)
    max_tokens: int = 16000
    temperature: float = 0.2


@runtime_checkable
class LLMProvider(Protocol):
    """Mọi hiện thực phải:

    - trả về **dict đã parse**, không trả chuỗi markdown;
    - dùng cơ chế ép JSON riêng của nhà cung cấp, không tự bóc ```json bằng regex;
    - gói lỗi trong `LLMError` và giữ nguyên văn thông báo gốc.
    """

    capabilities: ModelCapabilities
    model: str

    async def generate(self, request: GenerateRequest) -> tuple[dict[str, Any], TokenUsage]: ...

    async def health_check(self) -> HealthResult: ...
