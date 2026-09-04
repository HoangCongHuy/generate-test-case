"""Cấu hình đọc từ biến môi trường.

Thiếu biến bắt buộc thì ứng dụng **không khởi động** — thà chết lúc khởi động còn hơn
chạy với giá trị mặc định nguy hiểm (CODEBASE §8).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    # --- bắt buộc ---------------------------------------------------------
    database_url: str
    secret_key: str
    encryption_key: str
    upload_dir: Path
    template_dir: Path
    allowed_model_hosts: str = ""

    # --- tuỳ chọn ---------------------------------------------------------
    log_level: str = "INFO"
    log_format: str = "json"
    log_file: Path | None = None
    log_max_field_chars: int = 500
    audit_retention_days: int = 365
    max_upload_mb: int = 10
    max_generation_mb: int = 50
    session_max_age_s: int = 8 * 60 * 60
    max_failed_logins: int = 5
    lockout_minutes: int = 15
    upload_retention_days: int = 30
    stale_generation_minutes: int = 30
    llm_timeout_s: int = 300
    debug: bool = Field(default=False)

    @field_validator("database_url")
    @classmethod
    def _async_driver(cls, v: str) -> str:
        """SQLAlchemy async cần driver bất đồng bộ; chấp nhận cả chuỗi đồng bộ cho tiện."""
        if v.startswith("postgresql://"):
            return v.replace("postgresql://", "postgresql+psycopg://", 1)
        return v

    @property
    def seed_allowed_hosts(self) -> list[str]:
        """Giá trị hạt giống lần cài đầu (SRS NFR-O2) — nguồn sự thật lúc chạy là CSDL."""
        return [h.strip() for h in self.allowed_model_hosts.split(",") if h.strip()]

    @property
    def sync_database_url(self) -> str:
        """Chuỗi kết nối đồng bộ cho Alembic."""
        return self.database_url.replace("+psycopg_async", "+psycopg")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()  # type: ignore[call-arg]
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.template_dir.mkdir(parents=True, exist_ok=True)
    return settings
