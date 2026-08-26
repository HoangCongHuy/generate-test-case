# Báo cáo phân tích phong cách viết testcase VLXP và so sánh với đầu ra hiện tại

| | |
|---|---|
| **Mã tài liệu** | DEV-TCGEN-002 |
| **Phiên bản** | 1.0 |
| **Ngày lập** | 2026-08-26 |
| **Nguồn đối chiếu** | `VLXP_Testcase_Bổ sung nghiệp vụ.xlsx` (54 sheet, mỗi sheet một ticket/chức năng) |
| **Đi kèm** | `docs/CODEBASE.md` v1.2 (DEV-TCGEN-001) |

Báo cáo này trả lời: *file mẫu của khách viết testcase theo phong cách nào, đầu ra hiện tại của
tool giống/khác ở đâu, và muốn đầu ra "đúng khuôn" VLXP thì phải đổi gì.*

---

## 1. Nguồn đối chiếu

Workbook gồm 54 sheet, tên sheet theo quy ước `<ticket>_<chức năng>` — ví dụ
`1922_Search danh mục_Khóa học`, `2304_Sửa message login SSO khôn`, `API CTĐT+Khóa học`.
Mọi sheet dùng chung một skeleton; khác nhau ở prefix mã case và số cột browser.

## 2. Phong cách VLXP đã học

### 2.1. Skeleton sheet cố định (dòng 1–11)

```
D1  KỊCH BẢN KIỂM THỬ *
D2  Tên màn hình/Tên chức năng   | <tên chức năng>
D3  Mã trường hợp kiểm thử       | DMKH                      ← prefix viết tắt riêng
D4  Số THKT đạt (P)              | =COUNTIF($F$12:$F$580,"P")
D5  Số THKT không đạt (F)        | =COUNTIF($F$12:$F$580,"F")
D6  Số THKT đang xem xét (PE)    | =COUNTIF($F$12:$F$580,"PE")
D7  Số THKT chưa thực hiện       | =E8-E4-E5-E6
D8  Tổng số THKT                 | =COUNTA($E$12:$E$580)
D10 Mã THKT | Mục đích | Tiền đề | Bước | Kỳ vọng | Chrome (Lần 1|2|3) | KQ hiện tại | Mã lỗi | Ghi chú
```

- Khối thống kê D4–D8 là **công thức sống**: QA điền P/F/PE là số liệu tự nhảy.
- Header 2 tầng: dòng 10 tên browser, dòng 11 `Lần 1 | Lần 2 | Lần 3`. Sheet lớn thêm cột
  Firefox/IOS/Android (mỗi browser 3 lượt).

### 2.2. Mã case: prefix chức năng + formula tự đánh số

```
=IF(AND(E13="",E13=""),"",$E$3&"_"&ROW()-11-COUNTBLANK($E$12:E13))
```

- Mã hiển thị dạng `DMKH_1`, `DMCTDT_12`, `LGSSO_NE_3` — prefix lấy từ ô `E3`, số thứ tự tự
  chạy theo dòng, **tự bỏ qua dòng section** (dòng không có Kết quả mong muốn thì mã rỗng).
- Không ghi tay mã case; chèn/xoá dòng không vỡ số.

### 2.3. Phân cấp bằng dòng section, không bằng cột

Cây nhóm đi từ khái quát đến cụ thể, mỗi cấp là một dòng chỉ có tiêu đề ở cột Mục đích:

```
Chức năng Danh sách Chứng nhận mẫu
└─ Giao diện
   └─ Giao diện chung
└─ Kiểm tra validate
   ├─ Thanh tìm kiếm mẫu chứng chỉ: Text Input
   ├─ Dropdown Trạng thái
   └─ Btn: Thêm mới
```

Không có cột "Nhóm chức năng". Sheet `1922_Search danh mục_Khóa học` chia theo luồng UI:
`Giao diện chung → Lĩnh vực đào tạo (Validate, Bộ lọc, Chức năng lọc) → Khóa học → …`

### 2.4. Kỹ thuật viết từng case

**Mục đích kiểm thử** — cụm động từ ngắn, công thức chung `Kiểm tra <đối tượng>/<hành vi>`:
"Kiểm tra mặc định", "Kiểm tra danh sách giá trị", "Kiểm tra hoạt động khi chọn",
"Kiểm tra hoạt động bỏ lựa chọn".

**Ma trận biến thể trải thành dòng.** Một mục đích có N điều kiện → N dòng liên tiếp,
các dòng sau **bỏ trống cột Mục đích**, chỉ khác Tiền điều kiện:

| Mục đích | Tiền điều kiện | Bước | Kỳ vọng |
|---|---|---|---|
| Kiểm tra đăng nhập với tài khoản SSO sai thông tin | Tồn tại trên SSO + đã đồng bộ + sai mật khẩu | 1. Đăng nhập SSO | Lỗi: "Tài khoản hoặc mật khẩu không chính xác" |
| *(trống)* | Tồn tại trên SSO + KHÔNG đồng bộ + sai mật khẩu | 1. Đăng nhập SSO | Lỗi: "Tài khoản hoặc mật khẩu không chính xác" |
| *(trống)* | Tài khoản không tồn tại SSO | 1. Đăng nhập SSO | Lỗi: "Tài khoản hoặc mật khẩu không chính xác" |

**Bước thực hiện** — đánh số, luôn bắt đầu bằng điều hướng, kết thúc bằng hành vi quan sát:

```
1. Truy cập vào hệ thống
2. Click icon bộ lọc
3. Chọn 1 giá trị và kiểm tra hiển thị
```

Tiền điều kiện thường để trống vì bước 1 đã bao hàm "vào hệ thống"; tiền điều kiện chỉ ghi
khi cần trạng thái dữ liệu ("Có dữ liệu chứa keyword “test”", "User đã logout").

**Kết quả mong muốn đánh số mirror bước — dấu ấn đặc trưng nhất.** Bước nào sinh kỳ vọng đó,
cùng số; kỳ vọng con đánh `x.y`:

```
Bước:  2. Click 1 danh mục bất kỳ và kiểm tra hiển thị
Kỳ vọng: 2.1. Scroll đến Danh mục được chọn và focus vào Danh mục
         2.2. Danh sách khóa học thay đổi -> chỉ hiển thị danh sách khóa học của lĩnh vực được chọn
```

Mức độ cụ thể của kỳ vọng:
- Định dạng hiển thị nguyên văn: `[Tên viết tắt lĩnh vực đào tạo] – [Tên lĩnh vực đào tạo]`.
- Message lỗi trong ngoặc kép, đúng từng chữ.
- Danh sách giá trị dropdown liệt kê đủ (`- Hiển thị / - Ẩn`).
- Link Figma làm căn cứ thiết kế cho case giao diện.
- Placeholder ghi đích danh: `Placeholder "Tìm kiếm theo Tên hoặc Mã chứng nhận"`.

**Dữ liệu test nhúng vào tiền điều kiện/bước**, không có cột riêng. Không có cột
Loại (bình thường/biên) và Độ ưu tiên — độ quan trọng thể hiện qua vị trí trong cây section.

### 2.5. Vết thực thi

- Cột kết quả mỗi lượt chỉ nhận `P` / `F` / `PE`.
- `Kết quả hiện tại` ở một số sheet là formula lấy lượt mới nhất:
  `=IF(H14<>"",H14,IF(G14<>"",G14,IF(F14<>"",F14,"")))`.
- `Mã lỗi` = ticket Jira (`VLMS-1955`), `Ghi chú` = ghi chú tự do của BA/QA
  ("BA bảo trường trạng thái có giá trị tất cả nên không cần nút xóa -> Bỏ case này").

### 2.6. Sheet API

Đúng skeleton trên, chỉ khác nội dung: bước là thao tác gọi API, kỳ vọng là HTTP + body.

```
Mục đích:  Kiểm tra thiếu sesskey
Bước:      1. Gọi API không truyền parameter sesskey
           2. Giữ nguyên các parameter còn lại
           3. Kiểm tra response trả về
Kỳ vọng:   - API không xử lý request thành công
           - Trả lỗi unauthorized hoặc lỗi thiếu xác thực
           - Không trả dữ liệu CTĐT
```

Case API phủ: auth (sesskey hợp lệ/thiếu/sai/hết hạn/sau logout), từng parameter
(function, q…) với biến thể hợp lệ/thiếu/sai giá trị/rỗng/khoảng trắng/ký tự đặc biệt.

---

## 3. So sánh với đầu ra hiện tại của tool

| Khía cạnh | File mẫu VLXP | Tool đang gen | Đánh giá |
|---|---|---|---|
| Mã case | `<PREFIX>_<n>`, prefix riêng theo chức năng, formula tự chạy trong sheet | `TC-A1…TC-H2` theo nhóm phân loại, ghi giá trị chết (`schemas/case.py:15`, `renumber()`) | Lệch hệ mã |
| Phân nhóm | Dòng section theo **cây UI component** | Cột "Nhóm chức năng" theo **loại kiểm thử** A–H (`prompt/taxonomy.md`) | Khác tư duy phân loại |
| Bộ cột | Mã, Mục đích, Tiền đề, Bước, Kỳ vọng, lượt chạy browser, KQ hiện tại, Mã lỗi, Ghi chú | 12 cột: thêm STT, Nhóm, Dữ liệu, Loại, Độ ưu tiên; thiếu lượt chạy, Mã lỗi, Ghi chú (`export/default_columns.py:14-27`) | Thừa 5 cột, thiếu 3 cụm |
| Khối thống kê đầu sheet | COUNTIF P/F/PE/tổng, tự cập nhật | Biến tĩnh `{{screen_name}}`, `{{total_cases}}` (`scripts/build_default_template.py:120-125`) | Thiếu |
| Kỳ vọng | Đánh số mirror bước, con `x.y`, gạch đầu dòng | Một chuỗi phẳng duy nhất (`TestCase.expected`) | **Lệch phong cách rõ nhất** |
| Dữ liệu test | Nhúng tiền điều kiện/bước | Cột `Dữ liệu` riêng | Khác cấu trúc |
| Mục đích | `Kiểm tra X` + ma trận biến thể bỏ trống cột Mục đích | Mỗi case một title đầy đủ, không có cơ chế dòng biến thể | Thiếu kỹ thuật matrix |
| Thực thi | P/F/PE × Lần 1–3 × browser, KQ hiện tại formula, Mã lỗi Jira | 1 cột Kết quả thực tế + dropdown Trạng thái `Chưa chạy/Đạt/…` | Thiếu vết chạy lặp |
| Granularity | Mỗi biến thể điều kiện 1 dòng | Phủ theo nhóm A–H, không chỉ dẫn trải biến thể | Thiếu |
| Đơn vị bàn giao | Workbook nhiều sheet, tên sheet = ticket + chức năng | 1 lần sinh = 1 sheet data + sheet Thông tin chung | Khác quy ước |
| Căn cứ thiết kế | Link Figma trong kỳ vọng | Không có chỗ cho link căn cứ | Thiếu |

## 4. Phần đã trùng khớp — giữ lại

1. **Bước đánh số.** `_cell_value` đã ghép `"1. …"` khi xuất Excel (`export/excel_writer.py:44-46`).
2. **Chống bịa đặt.** Điều cấm trong `prompt/system.md:12-21` (không bịa id bản ghi, không bịa
   message lỗi, không bịa tên trường/nút) khớp văn hóa file mẫu: message nguyên văn, dữ liệu mô tả
   theo đặc điểm. Đây là điểm file mẫu không cần nói ra vì người viết thuộc hệ thống; tool làm
   tường minh hơn.
3. **Tiền điều kiện là trường riêng** (`TestCase.precondition`) — cùng khái niệm với cột
   Tiền điều kiện của mẫu.
4. **Bảng tra lỗi + nhóm bỏ qua có cấu trúc** (sheet Thông tin chung). File mẫu xử lý mảng này
   bằng Ghi chú/Mã lỗi rải rác; tool làm tập trung hơn — đây là phần tool hơn mẫu.
5. **Cơ chế map template theo bí danh** (`export/template_mapper.py`) đã có sẵn khung để nạp một
   mẫu Excel dạng VLXP mà không sửa writer.

## 5. Kết luận

Khoảng cách không nằm ở **nội dung** case — độ phủ E/F/G (lưu thành công, phân quyền/phân miền,
chặn phía server) của tool là thứ file mẫu không có — mà ở **hình thức bàn giao**: hệ mã, cấu trúc
cột, kỳ vọng mirror bước, dòng section theo cây UI, khối COUNTIF, và cột thực thi nhiều lượt.
QA quen file mẫu sẽ đánh giá đầu ra hiện tại là "đúng nội dung, sai khuôn".

## 6. Đề xuất thay đổi để đầu ra đúng khuôn VLXP

Ba nhóm việc, theo thứ tự phụ thuộc:

**N1 — Schema (`app/schemas/case.py`)**
- Thêm `section: str` (vị trí trong cây UI) và cho phép `title` rỗng ở dòng biến thể.
- Thêm `case_prefix` vào `CaseSet` (thay `TC-` ở profile VLXP).
- `data`, `case_type`, `priority` giữ ở schema (profile khác vẫn dùng) nhưng không xuất ở
  profile VLXP.

**N2 — Prompt (`app/prompt/`)**
- Title dạng `Kiểm tra X`; kỳ vọng đánh số mirror bước, con `x.y`; dữ liệu nhúng tiền điều kiện.
- Chỉ dẫn trải ma trận: một mục đích × N tiền điều kiện → N dòng.
- Sinh cây section theo component (Giao diện → Validate → từng control → từng thuộc tính).

**N3 — Export (`app/export/` + `scripts/`)**
- Mẫu template VLXP: skeleton dòng 1–11, khối COUNTIF, header 2 tầng Chrome Lần 1–3,
  cột Kết quả hiện tại / Mã lỗi / Ghi chú, formula mã case.
- `excel_writer.py`: hỗ trợ dòng section (không STT/mã) và formula ở cột mã thay vì giá trị chết.
- Quy ước tên sheet `<ticket>_<chức năng>` khi xuất nhiều sheet.

Lưu ý: N3 đụng đến hợp đồng 12 cột chuẩn của SRS Phụ lục D — nếu làm, cần quyết định đây là
**profile mẫu thứ hai** (khách hàng VLXP) chứ không thay mẫu mặc định, để không vỡ các khách
đang dùng khuôn hiện tại.

## 7. Trạng thái thực thi

Đã hiện thực theo `docs/PLAN_VLXP.md` (DEV-TCGEN-003) bằng **profile phong cách xuyên suốt**
`style_profile ∈ {default, vlxp}` — không thay khuôn mặc định:

- **N1** xong: `TestCase.section`, `CaseSet.case_prefix`; `renumber(style)`; cột
  `generation.style_profile`/`case_prefix`, `generation_case.section` (migration 0009/0010).
- **N2** xong: seed `prompt/system_vlxp.md` + `taxonomy_vlxp.md`; builder chọn seed theo profile.
- **N3** xong: `export/default_columns_vlxp.py` + `excel_writer_vlxp.py` (dòng section, mã công
  thức, COUNTIF sống, header 2 tầng), mẫu `mau-testcase-vlxp.xlsx` +
  `scripts/build_vlxp_template.py`.

Khác một điểm so với đề xuất §6: mẫu VLXP là **builtin thứ hai tham chiếu theo đường dẫn** (như
mẫu mặc định) thay vì một bản ghi `excel_template` trong CSDL — ít bề mặt hơn, vẫn không đặt
`is_default` nên không phá mẫu 12 cột chuẩn.
