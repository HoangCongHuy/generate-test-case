"""Dựng mẫu Excel mặc định của TestCase Generator.

Mẫu mặc định (SRS FR-7.6, Phụ lục E) là một file .xlsx **thật**, không phải một nhánh
code riêng: khi quản trị chưa nạp mẫu của công ty, `export_service` mở chính file này
rồi đổ dữ liệu y hệt cách nó xử lý mẫu công ty. Nhờ vậy chỉ có **một** đường xuất file,
và đường đó được chạy thử ở mọi lần xuất chứ không chỉ khi có mẫu.

File sinh ra được commit vào repo tại:

    app/export/templates/mau-testcase-mac-dinh.xlsx

Đặt trong `app/` chứ không phải `storage/` vì `storage/` là volume dữ liệu người dùng,
không đóng gói vào image (ARCHITECTURE §3) — mẫu mặc định phải đi theo image.

Chạy lại sau mỗi lần sửa mẫu:

    python scripts/build_default_template.py

Sửa mẫu thì sửa file này rồi sinh lại, **không** sửa tay file .xlsx — nếu không, mẫu
thành một khối nhị phân không ai xem lại được lịch sử thay đổi.
"""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.properties import PageSetupProperties

OUT_PATH = Path(__file__).resolve().parents[1] / "app/export/templates/mau-testcase-mac-dinh.xlsx"

# ---------------------------------------------------------------------------
# Hằng số bố cục — phần hợp đồng với export_service
# ---------------------------------------------------------------------------

SHEET_DATA = "Testcase"
SHEET_INFO = "Thông tin chung"
SHEET_GUIDE = "Hướng dẫn"
SHEET_LOOKUP = "DanhMuc"  # ẩn: nguồn cho ô chọn (data validation)

HEADER_ROW = 5  # dòng tiêu đề — export_service tự dò lại, đây chỉ là giá trị hạt giống
FIRST_DATA_ROW = HEADER_ROW + 1
PRESTYLED_ROWS = 200  # số dòng dữ liệu đã định dạng sẵn; vượt thì writer chép style dòng 6

# (tiêu đề cột, độ rộng, canh ngang)
COLUMNS: list[tuple[str, int, str]] = [
    ("STT", 6, "center"),
    ("Mã TC", 13, "center"),
    ("Nhóm chức năng", 22, "left"),
    ("Mô tả", 34, "left"),
    ("Tiền điều kiện", 28, "left"),
    ("Các bước thực hiện", 42, "left"),
    ("Dữ liệu", 26, "left"),
    ("Kết quả mong đợi", 40, "left"),
    ("Loại", 14, "center"),
    ("Độ ưu tiên", 13, "center"),
    ("Kết quả thực tế", 26, "left"),
    ("Trạng thái", 14, "center"),
]
LAST_COL = len(COLUMNS)
LAST_COL_LETTER = get_column_letter(LAST_COL)

CASE_TYPES = ["Bình thường", "Bất thường", "Biên"]
PRIORITIES = ["Cao", "Trung bình", "Thấp"]
STATUSES = ["Chưa chạy", "Đạt", "Không đạt", "Bị chặn", "Không áp dụng"]

GROUPS = [
    ("A", "Hiển thị và chế độ màn hình"),
    ("B", "Kiểm tra dữ liệu từng trường"),
    ("C", "Liên động giữa các trường"),
    ("D", "Nhánh nghiệp vụ"),
    ("E", "Lưu thành công"),
    ("F", "Phân quyền và phân miền"),
    ("G", "Chặn phía server khi bỏ qua giao diện"),
    ("H", "Ảnh hưởng chéo"),
]

# ---------------------------------------------------------------------------
# Bảng màu — một tông xanh đậm trung tính, in đen trắng vẫn đọc được
# ---------------------------------------------------------------------------

C_HEADER_BG = "1F4E79"
C_HEADER_FG = "FFFFFF"
C_TITLE = "1F4E79"
C_LABEL = "595959"
C_BORDER = "BFBFBF"
C_BAND = "F2F7FB"
C_SECTION_BG = "DDEBF7"

FONT_BASE = "Calibri"
SIZE_BASE = 11

thin = Side(style="thin", color=C_BORDER)
BORDER_ALL = Border(left=thin, right=thin, top=thin, bottom=thin)


def style_header_cell(cell) -> None:
    cell.font = Font(name=FONT_BASE, size=SIZE_BASE, bold=True, color=C_HEADER_FG)
    cell.fill = PatternFill("solid", fgColor=C_HEADER_BG)
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    cell.border = BORDER_ALL


def build_data_sheet(wb: Workbook):
    ws = wb.active
    ws.title = SHEET_DATA
    ws.sheet_view.showGridLines = False

    # -- Khối tiêu đề tài liệu: biến {{...}} do export_service thay --------------
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=LAST_COL)
    t = ws.cell(row=1, column=1, value="DANH SÁCH TESTCASE")
    t.font = Font(name=FONT_BASE, size=16, bold=True, color=C_TITLE)
    t.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 28

    meta = [
        (2, 1, "Màn hình / chức năng:", "{{screen_name}}", 4),
        (2, 8, "Mã ticket:", "{{ticket}}", 2),
        (3, 1, "Người tạo:", "{{author}}", 4),
        (3, 8, "Ngày tạo:", "{{created_at}}", 2),
    ]
    for row, col, label, placeholder, span in meta:
        c = ws.cell(row=row, column=col, value=label)
        c.font = Font(name=FONT_BASE, size=SIZE_BASE, bold=True, color=C_LABEL)
        c.alignment = Alignment(horizontal="left", vertical="center")
        ws.merge_cells(start_row=row, start_column=col + 1, end_row=row, end_column=col + span)
        v = ws.cell(row=row, column=col + 1, value=placeholder)
        v.font = Font(name=FONT_BASE, size=SIZE_BASE)
        v.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[2].height = 18
    ws.row_dimensions[3].height = 18
    ws.row_dimensions[4].height = 8  # dòng đệm, cố ý để trống

    # -- Dòng tiêu đề cột --------------------------------------------------------
    for idx, (title, width, _align) in enumerate(COLUMNS, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width
        style_header_cell(ws.cell(row=HEADER_ROW, column=idx, value=title))
    ws.row_dimensions[HEADER_ROW].height = 32

    # -- Định dạng sẵn vùng dữ liệu (ô trống, chỉ có khung và ngắt dòng) ---------
    last_row = FIRST_DATA_ROW + PRESTYLED_ROWS - 1
    for row in range(FIRST_DATA_ROW, last_row + 1):
        for idx, (_title, _w, align) in enumerate(COLUMNS, start=1):
            cell = ws.cell(row=row, column=idx)
            cell.font = Font(name=FONT_BASE, size=SIZE_BASE)
            cell.alignment = Alignment(
                horizontal=align,
                vertical="top",
                wrap_text=True,  # FR-7.7
            )
            cell.border = BORDER_ALL

    data_ref = f"A{FIRST_DATA_ROW}:{LAST_COL_LETTER}{last_row}"

    # Kẻ sọc theo dòng bằng định dạng có điều kiện: tự đúng kể cả khi thêm/xoá dòng
    ws.conditional_formatting.add(
        data_ref,
        FormulaRule(
            formula=[f'AND($B{FIRST_DATA_ROW}<>"",MOD(ROW()-{HEADER_ROW},2)=0)'],
            fill=PatternFill("solid", fgColor=C_BAND),
            stopIfTrue=False,
        ),
    )

    # Ưu tiên Cao: chữ đỏ đậm cho dễ quét mắt
    col_priority = get_column_letter(10)
    ws.conditional_formatting.add(
        f"{col_priority}{FIRST_DATA_ROW}:{col_priority}{last_row}",
        CellIsRule(operator="equal", formula=['"Cao"'], font=Font(bold=True, color="C00000")),
    )

    # Trạng thái: xanh / đỏ / cam / xám
    col_status = get_column_letter(12)
    status_ref = f"{col_status}{FIRST_DATA_ROW}:{col_status}{last_row}"
    for value, fg, bg in [
        ("Đạt", "006100", "C6EFCE"),
        ("Không đạt", "9C0006", "FFC7CE"),
        ("Bị chặn", "9C5700", "FFEB9C"),
        ("Không áp dụng", "7F7F7F", "EDEDED"),
    ]:
        ws.conditional_formatting.add(
            status_ref,
            CellIsRule(
                operator="equal",
                formula=[f'"{value}"'],
                font=Font(bold=True, color=fg),
                fill=PatternFill("solid", fgColor=bg),
            ),
        )

    # -- Ô chọn (dropdown) -------------------------------------------------------
    validations = [
        (9, f"'{SHEET_LOOKUP}'!$A$2:$A${1 + len(CASE_TYPES)}"),
        (10, f"'{SHEET_LOOKUP}'!$B$2:$B${1 + len(PRIORITIES)}"),
        (12, f"'{SHEET_LOOKUP}'!$C$2:$C${1 + len(STATUSES)}"),
    ]
    for col_idx, formula in validations:
        dv = DataValidation(type="list", formula1=formula, allow_blank=True, showDropDown=False)
        dv.error = "Giá trị không nằm trong danh sách cho phép."
        dv.errorTitle = "Giá trị không hợp lệ"
        dv.prompt = "Chọn một giá trị trong danh sách."
        ws.add_data_validation(dv)
        letter = get_column_letter(col_idx)
        dv.add(f"{letter}{FIRST_DATA_ROW}:{letter}{last_row}")

    # -- Điều hướng và in ấn -----------------------------------------------------
    ws.auto_filter.ref = f"A{HEADER_ROW}:{LAST_COL_LETTER}{last_row}"
    ws.freeze_panes = f"C{FIRST_DATA_ROW}"  # giữ tiêu đề + cột STT, Mã TC

    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = f"{HEADER_ROW}:{HEADER_ROW}"
    ws.print_area = f"A1:{LAST_COL_LETTER}{last_row}"
    return ws


def _section(ws, row: int, text: str, span: int) -> int:
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=span)
    c = ws.cell(row=row, column=1, value=text)
    c.font = Font(name=FONT_BASE, size=12, bold=True, color=C_TITLE)
    c.fill = PatternFill("solid", fgColor=C_SECTION_BG)
    c.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[row].height = 22
    return row + 1


def _table_header(ws, row: int, titles: list[str]) -> int:
    for idx, title in enumerate(titles, start=1):
        style_header_cell(ws.cell(row=row, column=idx, value=title))
    ws.row_dimensions[row].height = 22
    return row + 1


def _blank_rows(ws, start: int, count: int, cols: int) -> int:
    for row in range(start, start + count):
        for col in range(1, cols + 1):
            cell = ws.cell(row=row, column=col)
            cell.font = Font(name=FONT_BASE, size=SIZE_BASE)
            cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            cell.border = BORDER_ALL
    return start + count


def build_info_sheet(wb: Workbook):
    """Trang chứa phần không nhét vừa lưới case: tiền điều kiện chung, bảng tra lỗi,
    nhóm bị bỏ qua kèm lý do (FR-5.4, FR-5.7, FR-5.8)."""
    ws = wb.create_sheet(SHEET_INFO)
    ws.sheet_view.showGridLines = False
    for letter, width in [("A", 10), ("B", 40), ("C", 60), ("D", 24)]:
        ws.column_dimensions[letter].width = width

    ws.merge_cells("A1:D1")
    t = ws.cell(row=1, column=1, value="THÔNG TIN CHUNG CỦA BỘ TESTCASE")
    t.font = Font(name=FONT_BASE, size=14, bold=True, color=C_TITLE)
    t.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 26

    row = 3
    row = _section(ws, row, "1. Tiền điều kiện chung  {{general_preconditions}}", 4)
    row = _table_header(ws, row, ["STT", "Nội dung cần chuẩn bị", "Ghi chú", ""])
    row = _blank_rows(ws, row, 12, 4)

    row += 1
    row = _section(ws, row, "2. Bảng tra thông báo lỗi  {{error_messages}}", 4)
    row = _table_header(ws, row, ["STT", "Trường / ngữ cảnh", "Thông báo lỗi", "Nguồn"])
    row = _blank_rows(ws, row, 15, 4)

    row += 1
    row = _section(ws, row, "3. Nhóm không sinh case và lý do  {{skipped_groups}}", 4)
    row = _table_header(ws, row, ["Nhóm", "Tên nhóm", "Lý do bỏ qua", ""])
    _blank_rows(ws, row, 8, 4)

    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    return ws


def build_guide_sheet(wb: Workbook):
    """Chú giải cho người nhận file: nhóm case A–H, loại case, trạng thái."""
    ws = wb.create_sheet(SHEET_GUIDE)
    ws.sheet_view.showGridLines = False
    for letter, width in [("A", 10), ("B", 46), ("C", 62)]:
        ws.column_dimensions[letter].width = width

    ws.merge_cells("A1:C1")
    t = ws.cell(row=1, column=1, value="CHÚ GIẢI")
    t.font = Font(name=FONT_BASE, size=14, bold=True, color=C_TITLE)
    t.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 26

    row = 3
    row = _section(ws, row, "Nhóm chức năng", 3)
    row = _table_header(ws, row, ["Nhóm", "Tên nhóm", "Nội dung kiểm"])
    meanings = {
        "A": "Bố cục màn hình, chế độ tạo/sửa/xem, giá trị mặc định, trường chỉ đọc",
        "B": "Ràng buộc từng trường: bắt buộc, độ dài, định dạng, trùng lặp, cặp ngày",
        "C": "Trường phụ thuộc nhau: đổi trường này thì trường kia nạp lại hay bị xoá",
        "D": "Từng nhánh điều kiện nghiệp vụ mô tả trong tài liệu",
        "E": "Lưu thành công theo từng nhánh, kèm bước kiểm chứng dữ liệu sau khi lưu",
        "F": "Phân quyền và phân miền theo cây tổ chức của người dùng",
        "G": "Chặn phía server khi người dùng gửi thẳng giá trị mà giao diện không cho chọn",
        "H": "Ảnh hưởng chéo: thao tác ở màn này làm đổi dữ liệu ở màn khác",
    }
    for code, name in GROUPS:
        for col, value in enumerate([code, name, meanings[code]], start=1):
            c = ws.cell(row=row, column=col, value=value)
            c.font = Font(name=FONT_BASE, size=SIZE_BASE, bold=(col == 1))
            c.alignment = Alignment(
                horizontal="center" if col == 1 else "left", vertical="top", wrap_text=True
            )
            c.border = BORDER_ALL
        row += 1

    row += 1
    row = _section(ws, row, "Loại testcase", 3)
    row = _table_header(ws, row, ["Loại", "Ý nghĩa", ""])
    for name, meaning in [
        ("Bình thường", "Luồng đúng, dữ liệu hợp lệ"),
        ("Bất thường", "Dữ liệu sai hoặc thao tác không được phép, hệ thống phải từ chối"),
        ("Biên", "Giá trị ở đúng ranh giới cho phép hoặc vượt đúng một đơn vị"),
    ]:
        ws.cell(row=row, column=1, value=name).border = BORDER_ALL
        ws.cell(row=row, column=2, value=meaning).border = BORDER_ALL
        ws.cell(row=row, column=3).border = BORDER_ALL
        for col in range(1, 4):
            ws.cell(row=row, column=col).font = Font(name=FONT_BASE, size=SIZE_BASE)
            ws.cell(row=row, column=col).alignment = Alignment(vertical="top", wrap_text=True)
        row += 1

    row += 1
    row = _section(ws, row, "Trạng thái thực thi", 3)
    row = _table_header(ws, row, ["Trạng thái", "Ý nghĩa", ""])
    for name, meaning in [
        ("Chưa chạy", "Giá trị mặc định khi xuất file"),
        ("Đạt", "Kết quả thực tế khớp kết quả mong đợi"),
        ("Không đạt", "Lệch so với kết quả mong đợi — cần mở lỗi"),
        ("Bị chặn", "Không chạy được vì phụ thuộc lỗi khác hoặc thiếu dữ liệu"),
        ("Không áp dụng", "Không còn phù hợp với phạm vi lần kiểm thử này"),
    ]:
        ws.cell(row=row, column=1, value=name).border = BORDER_ALL
        ws.cell(row=row, column=2, value=meaning).border = BORDER_ALL
        ws.cell(row=row, column=3).border = BORDER_ALL
        for col in range(1, 4):
            ws.cell(row=row, column=col).font = Font(name=FONT_BASE, size=SIZE_BASE)
            ws.cell(row=row, column=col).alignment = Alignment(vertical="top", wrap_text=True)
        row += 1

    row += 1
    note = ws.cell(
        row=row,
        column=1,
        value=(
            "Chuỗi (chưa xác định — cần đối chiếu) nghĩa là tài liệu nghiệp vụ đầu vào không "
            "nêu rõ nội dung đó; người kiểm thử phải đối chiếu lại với BA trước khi chạy."
        ),
    )
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
    note.font = Font(name=FONT_BASE, size=SIZE_BASE, italic=True, color=C_LABEL)
    note.alignment = Alignment(vertical="top", wrap_text=True)
    ws.row_dimensions[row].height = 30
    return ws


def build_lookup_sheet(wb: Workbook):
    """Trang ẩn: nguồn dữ liệu cho các ô chọn. Sửa ở đây là đổi được danh sách mà
    không phải sửa mã nguồn."""
    ws = wb.create_sheet(SHEET_LOOKUP)
    for col, (title, values) in enumerate(
        [("Loại", CASE_TYPES), ("Độ ưu tiên", PRIORITIES), ("Trạng thái", STATUSES)], start=1
    ):
        header = ws.cell(row=1, column=col, value=title)
        header.font = Font(name=FONT_BASE, size=SIZE_BASE, bold=True)
        for offset, value in enumerate(values, start=2):
            ws.cell(row=offset, column=col, value=value)
        ws.column_dimensions[get_column_letter(col)].width = 18
    ws.sheet_state = "hidden"
    return ws


def main() -> None:
    wb = Workbook()
    build_data_sheet(wb)
    build_info_sheet(wb)
    build_guide_sheet(wb)
    build_lookup_sheet(wb)

    wb.properties.title = "Mẫu testcase mặc định — TestCase Generator"
    wb.properties.creator = "TestCase Generator"
    wb.properties.description = (
        "Mẫu mặc định dùng khi quản trị chưa nạp mẫu Excel của công ty (SRS FR-7.6, Phụ lục E)."
    )

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT_PATH)
    print(f"Đã ghi {OUT_PATH} ({OUT_PATH.stat().st_size:,} byte)")


if __name__ == "__main__":
    main()
