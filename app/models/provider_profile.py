from __future__ import annotations

from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Identity,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JsonB, TimestampMixin

KINDS = ("builtin", "openai_compatible", "custom")
AUTH_MODES = ("bearer", "header", "query", "none")
IMAGE_FORMATS = ("openai_image_url", "anthropic_base64", "gemini_inline_data", "none")


class ProviderProfile(Base, TimestampMixin):
    """Hồ sơ mô hình — cổng khai báo cách gọi một mô hình (SRS FR-10)."""

    __tablename__ = "provider_profile"
    __table_args__ = (
        CheckConstraint("kind IN ('builtin','openai_compatible','custom')", name="ck_profile_kind"),
        CheckConstraint(
            "auth_mode IN ('bearer','header','query','none')", name="ck_profile_auth_mode"
        ),
        CheckConstraint(
            "image_format IN ('openai_image_url','anthropic_base64','gemini_inline_data','none')",
            name="ck_profile_image_format",
        ),
        CheckConstraint("http_method IN ('POST','GET')", name="ck_profile_http_method"),
        CheckConstraint("timeout_s BETWEEN 5 AND 600", name="ck_profile_timeout"),
        CheckConstraint(
            "kind <> 'builtin' OR builtin_code IS NOT NULL", name="ck_profile_builtin_code"
        ),
        CheckConstraint(
            "kind <> 'custom' OR (endpoint_url IS NOT NULL AND payload_template IS NOT NULL "
            "AND response_path IS NOT NULL)",
            name="ck_profile_custom_fields",
        ),
        CheckConstraint(
            "auth_mode NOT IN ('header','query') OR auth_param_name IS NOT NULL",
            name="ck_profile_auth_param",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    owner_user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("user.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    builtin_code: Mapped[str | None] = mapped_column(String(32))
    endpoint_url: Mapped[str | None] = mapped_column(Text)
    http_method: Mapped[str] = mapped_column(
        String(8), nullable=False, server_default=text("'POST'")
    )
    headers_json: Mapped[list[Any]] = mapped_column(JsonB, nullable=False, default=list)
    auth_mode: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'bearer'")
    )
    auth_param_name: Mapped[str | None] = mapped_column(String(100))
    payload_template: Mapped[dict[str, Any] | None] = mapped_column(JsonB)
    response_path: Mapped[str | None] = mapped_column(Text)
    usage_path_json: Mapped[dict[str, Any] | None] = mapped_column(JsonB)
    image_format: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default=text("'none'")
    )
    supports_vision: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    supports_json_schema: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    default_model: Mapped[str | None] = mapped_column(String(200))
    # Danh sách model cho ô chọn. Là **dữ liệu**, không phải mã (SRS RB-06): quản trị sửa
    # trên UI-09, không cần triển khai lại. Dùng làm dự phòng khi không gọi được API liệt kê.
    models_json: Mapped[list[Any]] = mapped_column(JsonB, nullable=False, default=list)
    timeout_s: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("120"))
    # Model suy luận tính cả phần nghĩ vào hạn mức này, nên trần của mỗi nhà cung cấp
    # một khác — gpt-4o chỉ nhận 16384, Claude nhận 64000 (SRS FR-10.6).
    max_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("16000"))
    # 0 = xin cả tám nhóm trong một lượt (mặc định cũ). 1..8 = số nhóm mỗi lượt gọi, dành cho
    # model nghĩ nhiều hoặc gateway hay đứt giữa chừng (FR-5.10).
    groups_per_call: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    verify_tls: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    is_seeded: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    created_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("user.id", ondelete="SET NULL")
    )

    @property
    def is_shared(self) -> bool:
        return self.owner_user_id is None
