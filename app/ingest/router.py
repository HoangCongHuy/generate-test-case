"""Chọn bộ đọc theo **loại file thật**, không theo phần mở rộng (SRS NFR-S6)."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

import filetype

from app.ingest.docx_reader import read_docx
from app.ingest.errors import IngestError
from app.ingest.image_reader import read_image
from app.ingest.pdf_reader import read_pdf
from app.ingest.xlsx_reader import read_xlsx
from app.providers.base import ImageBlock

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
TEXT_EXTENSIONS = (".md", ".txt", ".markdown", ".csv")
IMAGE_MIMES = ("image/png", "image/jpeg")


@dataclass(slots=True)
class ReadFile:
    filename: str
    kind: str  # document | image
    mime: str
    size_bytes: int
    sha256: str
    text: str = ""
    image: ImageBlock | None = None

    @property
    def extracted_chars(self) -> int:
        return len(self.text)


@dataclass(slots=True)
class ReadResult:
    files: list[ReadFile] = field(default_factory=list)

    @property
    def text(self) -> str:
        blocks = [
            f"## Tệp: {f.filename}\n\n{f.text}"
            for f in self.files
            if f.kind == "document" and f.text
        ]
        return "\n\n---\n\n".join(blocks)

    @property
    def images(self) -> list[ImageBlock]:
        return [f.image for f in self.files if f.image is not None]


def sniff_mime(content: bytes, filename: str) -> str:
    guessed = filetype.guess(content)
    if guessed is not None:
        return guessed.mime

    # Từ đây trở xuống là tệp `filetype` không nhận ra — thường là văn bản thuần.
    # Kiểm tra NỘI DUNG trước, không tin phần mở rộng (NFR-S6): byte NUL không bao giờ
    # xuất hiện trong văn bản thật, và `b"\x00\x01"` vẫn giải mã UTF-8 thành công nên
    # nếu chỉ dựa vào decode thì tệp nhị phân đặt tên `.txt` sẽ lọt qua.
    head = content[:8192]
    if b"\x00" in head:
        return "application/octet-stream"
    try:
        content.decode("utf-8")
    except UnicodeDecodeError:
        return "application/octet-stream"

    if filename.lower().endswith(TEXT_EXTENSIONS):
        return "text/plain"
    return "text/plain"


def read_one(content: bytes, filename: str) -> ReadFile:
    mime = sniff_mime(content, filename)
    digest = hashlib.sha256(content).hexdigest()
    common = {
        "filename": filename,
        "mime": mime,
        "size_bytes": len(content),
        "sha256": digest,
    }

    if mime in IMAGE_MIMES:
        return ReadFile(kind="image", image=read_image(content, filename), **common)
    if mime == DOCX_MIME:
        return ReadFile(kind="document", text=read_docx(content, filename), **common)
    if mime == XLSX_MIME:
        return ReadFile(kind="document", text=read_xlsx(content, filename), **common)
    if mime == "application/pdf":
        return ReadFile(kind="document", text=read_pdf(content, filename), **common)
    if mime.startswith("text/"):
        return ReadFile(kind="document", text=content.decode("utf-8", errors="replace"), **common)

    raise IngestError(
        f"Định dạng của tệp '{filename}' không được hỗ trợ ({mime}). "
        "Chỉ nhận .md, .txt, .docx, .pdf, .xlsx và ảnh .png/.jpg.",
        filename=filename,
    )


def read_all(files: list[tuple[str, bytes]]) -> ReadResult:
    return ReadResult(files=[read_one(content, name) for name, content in files])
