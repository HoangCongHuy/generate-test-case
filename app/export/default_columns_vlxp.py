"""Bộ cột và bố cục cho phong cách VLXP (DEV-TCGEN-003).

Đây là **profile mẫu thứ hai** — không thay khuôn 12 cột chuẩn (SRS Phụ lục D). Chỉ dùng khi lần
sinh có `style_profile == "vlxp"`.
"""

from __future__ import annotations

from pathlib import Path

BUILTIN_VLXP_TEMPLATE_PATH = Path(__file__).parent / "templates" / "mau-testcase-vlxp.xlsx"
BUILTIN_VLXP_SHEET_NAME = "Testcase"
BUILTIN_INFO_SHEET = "Thông tin chung"

# --- Bố cục (hợp đồng giữa scripts/build_vlxp_template.py và excel_writer_vlxp.py) -----------
HEADER_ROW = 10  # dòng tiêu đề lá (Mã THKT | Mục đích | …); dòng 9 là super-header "Chrome"
FIRST_DATA_ROW = HEADER_ROW + 1
PRESTYLED_ROWS = 300
PREFIX_CELL = "B3"  # ô chứa tiền tố mã case ($B$3 trong công thức)
LAST_COL = 11  # tới cột Ghi chú (K)

# Cột nội dung do writer đổ (1-based). Các cột lượt chạy/KQ/Mã lỗi/Ghi chú để trống cho QA.
COL_CODE = 1  # A — Mã THKT (công thức tự đánh số)
COL_PURPOSE = 2  # B — Mục đích
COL_PRECOND = 3  # C — Tiền điều kiện
COL_STEPS = 4  # D — Bước
COL_EXPECTED = 5  # E — Kỳ vọng
RESULT_COL_LETTER = "I"  # KQ hiện tại — nguồn đếm P/F/PE
EXPECTED_COL_LETTER = "E"  # cột Kỳ vọng — công thức mã bỏ qua dòng section (Kỳ vọng rỗng)

# Khoá nội bộ → tiêu đề cột trong mẫu VLXP (chỉ 5 cột nội dung cần ánh xạ).
VLXP_COLUMNS: list[tuple[str, str]] = [
    ("code", "Mã THKT"),
    ("title", "Mục đích"),
    ("precondition", "Tiền điều kiện"),
    ("steps", "Bước"),
    ("expected", "Kỳ vọng"),
]

VLXP_ALIASES: dict[str, str] = {
    "Mã trường hợp kiểm thử": "Mã THKT",
    "Mã THKT": "Mã THKT",
    "Mã case": "Mã THKT",
    "Mã": "Mã THKT",
    "Mục đích kiểm thử": "Mục đích",
    "Mục tiêu": "Mục đích",
    "Tiền đề": "Tiền điều kiện",
    "Điều kiện tiên quyết": "Tiền điều kiện",
    "Các bước thực hiện": "Bước",
    "Các bước": "Bước",
    "Thao tác": "Bước",
    "Kết quả mong đợi": "Kỳ vọng",
    "Kết quả mong muốn": "Kỳ vọng",
    "Kết quả kỳ vọng": "Kỳ vọng",
}
