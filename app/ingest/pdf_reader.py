"""Đọc `.pdf`. Bản quét không có lớp text thì **báo lỗi rõ**, không đoán (SRS FR-4.5)."""

from __future__ import annotations

from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.ingest.errors import IngestError

MIN_CHARS_PER_PAGE = 20


def read_pdf(content: bytes, filename: str = "") -> str:
    try:
        reader = PdfReader(BytesIO(content))
    except PdfReadError as exc:
        raise IngestError(
            "Không đọc được tệp PDF. Tệp có thể hỏng hoặc đang bị đặt mật khẩu.",
            filename=filename,
        ) from exc

    pages = [(page.extract_text() or "").strip() for page in reader.pages]
    text = "\n\n".join(p for p in pages if p)

    if pages and len(text) < MIN_CHARS_PER_PAGE * len(pages):
        raise IngestError(
            "Tệp PDF này là bản quét, không trích được chữ. "
            "Hãy đính kèm dưới dạng ảnh (.png/.jpg) để mô hình đọc bằng thị giác.",
            filename=filename,
        )
    return text
