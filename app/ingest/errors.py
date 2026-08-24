from __future__ import annotations


class IngestError(ValueError):
    """Lỗi đọc tài liệu — luôn kèm hành động khắc phục (SRS NFR-U3)."""

    def __init__(self, message: str, *, filename: str = "") -> None:
        super().__init__(message)
        self.filename = filename
        self.message = message
