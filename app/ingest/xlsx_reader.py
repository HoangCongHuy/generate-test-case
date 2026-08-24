"""Đọc `.xlsx` → bảng markdown (SRS FR-4.6)."""

from __future__ import annotations

from io import BytesIO

from openpyxl import load_workbook

from app.ingest.errors import IngestError

MAX_ROWS_PER_SHEET = 300


def read_xlsx(content: bytes, filename: str = "") -> str:
    try:
        workbook = load_workbook(BytesIO(content), data_only=True, read_only=True)
    except Exception as exc:  # noqa: BLE001 - openpyxl ném nhiều loại lỗi
        raise IngestError(
            "Không mở được tệp Excel. Tệp có thể hỏng hoặc là định dạng .xls cũ — "
            "hãy lưu lại ở định dạng .xlsx.",
            filename=filename,
        ) from exc

    parts: list[str] = []
    for sheet in workbook.worksheets:
        rows: list[list[str]] = []
        for index, row in enumerate(sheet.iter_rows(values_only=True)):
            if index >= MAX_ROWS_PER_SHEET:
                rows.append([f"… (còn nữa, đã cắt ở {MAX_ROWS_PER_SHEET} dòng)"])
                break
            values = ["" if v is None else str(v).strip().replace("\n", " ") for v in row]
            if any(values):
                rows.append(values)
        if not rows:
            continue
        width = max(len(r) for r in rows)
        rows = [r + [""] * (width - len(r)) for r in rows]
        head, *body = rows
        lines = [
            f"## Trang tính: {sheet.title}",
            "",
            "| " + " | ".join(head) + " |",
            "|" + "---|" * width,
        ]
        lines += ["| " + " | ".join(r) + " |" for r in body]
        parts.append("\n".join(lines))
    workbook.close()
    return "\n\n".join(parts)
