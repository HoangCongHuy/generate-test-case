"""Bộ chuyển đổi tài liệu (SRS NFR-M5, AC-F5)."""

from __future__ import annotations

from io import BytesIO

import pytest
from docx import Document
from openpyxl import Workbook

from app.ingest.chunker import fit
from app.ingest.errors import IngestError
from app.ingest.router import read_one, sniff_mime


def _docx_bytes() -> bytes:
    document = Document()
    document.add_heading("Màn hình sửa danh mục", level=1)
    document.add_paragraph("Trường Tên danh mục là bắt buộc.")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Trường"
    table.cell(0, 1).text = "Ràng buộc"
    table.cell(1, 0).text = "Tên danh mục"
    table.cell(1, 1).text = "Bắt buộc, tối đa 255 ký tự"
    document.add_paragraph("Kết thúc mô tả.")
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_docx_trich_duoc_ca_bang() -> None:
    """AC-F5 — bảng trong .docx phải xuất hiện trong ngữ cảnh gửi cho model."""
    result = read_one(_docx_bytes(), "yeu-cau.docx")
    assert result.kind == "document"
    assert "Tên danh mục" in result.text
    assert "Bắt buộc, tối đa 255 ký tự" in result.text
    assert "|" in result.text  # đã chuyển thành bảng markdown


def test_docx_giu_dung_thu_tu_doan_van_va_bang() -> None:
    """Ghép hai danh sách rời của python-docx sẽ đẩy bảng xuống cuối, mất mạch nội dung."""
    text = read_one(_docx_bytes(), "yeu-cau.docx").text
    assert text.index("Trường Tên danh mục là bắt buộc.") < text.index("| Trường |")
    assert text.index("| Trường |") < text.index("Kết thúc mô tả.")


def test_xlsx_thanh_bang_markdown() -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Ràng buộc"
    sheet.append(["Trường", "Bắt buộc"])
    sheet.append(["Tên", "Có"])
    buffer = BytesIO()
    workbook.save(buffer)
    result = read_one(buffer.getvalue(), "rang-buoc.xlsx")
    assert "## Trang tính: Ràng buộc" in result.text
    assert "| Trường | Bắt buộc |" in result.text


def test_pdf_ban_quet_bao_loi_ro_rang() -> None:
    """SRS FR-4.5 — không đoán, phải gợi ý đính kèm dạng ảnh."""
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = BytesIO()
    writer.write(buffer)
    with pytest.raises(IngestError) as exc:
        read_one(buffer.getvalue(), "ban-quet.pdf")
    assert "bản quét" in str(exc.value)
    assert "ảnh" in str(exc.value)


def test_nhan_dien_theo_noi_dung_that_khong_theo_duoi_file() -> None:
    """SRS NFR-S6 — đổi phần mở rộng không lừa được bộ nhận diện."""
    assert sniff_mime(_docx_bytes(), "gia-danh.txt").endswith("wordprocessingml.document")


def test_chan_tep_nhi_phan() -> None:
    with pytest.raises(IngestError):
        read_one(b"\x00\x01\x02\x03nhi phan", "x.txt")


def test_cat_tai_lieu_dai_va_bao_ro() -> None:
    """SRS FR-4.9 — cắt thì phải nói cho người dùng biết."""
    long_text = "# Phần một\n" + "x" * 300 + "\n# Phần hai\n" + "y" * 300
    result = fit(long_text, 200)
    assert result.was_truncated
    assert result.dropped_chars > 0
    assert "đã bị cắt bớt" in result.text


def test_tai_lieu_ngan_khong_bi_dung_toi() -> None:
    result = fit("ngắn gọn", 1000)
    assert not result.was_truncated
    assert result.text == "ngắn gọn"
