"""Đọc `.docx` — **cả bảng**, không chỉ đoạn văn (SRS FR-4.4)."""

from __future__ import annotations

from io import BytesIO

from docx import Document
from docx.document import Document as DocxDocument
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.ingest.errors import IngestError


def _iter_blocks(document: DocxDocument):
    """Duyệt đoạn văn và bảng **theo đúng thứ tự xuất hiện** trong tài liệu.

    python-docx phơi `paragraphs` và `tables` thành hai danh sách rời; ghép hai danh sách
    đó lại sẽ làm bảng rơi hết xuống cuối và mất mạch nội dung.
    """
    body = document.element.body
    for child in body.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, document)
        elif isinstance(child, CT_Tbl):
            yield Table(child, document)


def _table_to_markdown(table: Table) -> str:
    rows = [[cell.text.strip().replace("\n", " ") for cell in row.cells] for row in table.rows]
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    head, *body = rows
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * width]
    lines += ["| " + " | ".join(r) + " |" for r in body]
    return "\n".join(lines)


def read_docx(content: bytes, filename: str = "") -> str:
    try:
        document = Document(BytesIO(content))
    except Exception as exc:  # noqa: BLE001 - python-docx ném nhiều loại lỗi
        raise IngestError(
            "Không mở được tệp .docx. Tệp có thể hỏng hoặc là định dạng .doc cũ — "
            "hãy lưu lại bằng Word ở định dạng .docx rồi thử lại.",
            filename=filename,
        ) from exc

    parts: list[str] = []
    for block in _iter_blocks(document):
        if isinstance(block, Paragraph):
            text = block.text.strip()
            if not text:
                continue
            style = (block.style.name or "").lower()
            if style.startswith("heading"):
                level = "".join(ch for ch in style if ch.isdigit()) or "2"
                parts.append("#" * min(int(level) + 1, 6) + " " + text)
            else:
                parts.append(text)
        else:
            markdown = _table_to_markdown(block)
            if markdown:
                parts.append(markdown)
    return "\n\n".join(parts)
