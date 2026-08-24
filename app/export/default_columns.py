"""Tên 12 cột chuẩn và ánh xạ nhãn tiếng Việt (SRS Phụ lục D)."""

from __future__ import annotations

from pathlib import Path

BUILTIN_TEMPLATE_PATH = Path(__file__).parent / "templates" / "mau-testcase-mac-dinh.xlsx"
BUILTIN_TEMPLATE_NAME = "Mẫu mặc định (cài sẵn)"
BUILTIN_SHEET_NAME = "Testcase"
BUILTIN_INFO_SHEET = "Thông tin chung"
BUILTIN_HEADER_ROW = 5

# Khoá nội bộ → tiêu đề cột trong mẫu
COLUMNS: list[tuple[str, str]] = [
    ("stt", "STT"),
    ("code", "Mã TC"),
    ("group", "Nhóm chức năng"),
    ("title", "Mô tả"),
    ("precondition", "Tiền điều kiện"),
    ("steps", "Các bước thực hiện"),
    ("data", "Dữ liệu"),
    ("expected", "Kết quả mong đợi"),
    ("case_type", "Loại"),
    ("priority", "Độ ưu tiên"),
    ("actual", "Kết quả thực tế"),
    ("status", "Trạng thái"),
]
COLUMN_KEYS = [key for key, _ in COLUMNS]
COLUMN_TITLES = [title for _, title in COLUMNS]

# Ánh xạ **một chiều, chỉ dùng lúc xuất** (SRS FR-7.12).
# Trong CSDL và trong JSON của mô hình vẫn là giá trị nội bộ.
CASE_TYPE_LABELS = {
    "normal": "Bình thường",
    "abnormal": "Bất thường",
    "boundary": "Biên",
}
DEFAULT_STATUS = "Chưa chạy"

# Bí danh cột mặc định — quản trị bổ sung thêm ở UI-08 (FR-7.5)
DEFAULT_ALIASES: dict[str, str] = {
    "Điều kiện tiên quyết": "Tiền điều kiện",
    "Tiền đề": "Tiền điều kiện",
    "Các bước": "Các bước thực hiện",
    "Thao tác": "Các bước thực hiện",
    "Kết quả kỳ vọng": "Kết quả mong đợi",
    "Kết quả dự kiến": "Kết quả mong đợi",
    "Mã testcase": "Mã TC",
    "Mã case": "Mã TC",
    "Mức độ": "Độ ưu tiên",
    "Ưu tiên": "Độ ưu tiên",
    "Loại case": "Loại",
    "Nhóm": "Nhóm chức năng",
    "Chức năng": "Nhóm chức năng",
    "Nội dung kiểm thử": "Mô tả",
    "Mô tả testcase": "Mô tả",
}
