# Kế hoạch đưa đầu ra tool về "đúng khuôn" VLXP

| | |
|---|---|
| **Mã tài liệu** | DEV-TCGEN-003 |
| **Phiên bản** | 1.0 |
| **Ngày lập** | 2026-08-27 |
| **Nguồn yêu cầu** | `docs/STYLE_REPORT.md` v1.0 (DEV-TCGEN-002), mục 6 |
| **Đi kèm** | `docs/CODEBASE.md` v1.2 (DEV-TCGEN-001), `docs/SRS.md` v1.4 |
| **Trạng thái** | Đề xuất — chờ duyệt trước khi code |

Tài liệu này biến ba nhóm việc N1/N2/N3 trong báo cáo phong cách thành **kế hoạch thi công theo
thứ tự phụ thuộc**, gắn với file thật, có tiêu chí nghiệm thu và cách kiểm chứng từng phase.

---

## 1. Quyết định kiến trúc trục — Profile phong cách xuyên suốt

Báo cáo (mục 6) chỉ gắn "profile thứ hai" vào N3 (export). Đọc code cho thấy **chưa đủ**:

- `prompt/builder.py:17-19` nạp cứng `SEED_SYSTEM / SEED_TAXONOMY / SEED_CONTEXT_VLXP`; `system.md`
  ép mã `TC-<nhóm>` và độ phủ A–H. Đổi prompt sang phong cách VLXP toàn cục ⇒ **vỡ mọi khách đang
  dùng khuôn mặc định**.
- `schemas/case.py` là **trục xoay** (CODEBASE §4.1): sửa nó là sửa 4 chỗ (đích JSON của mô hình,
  bộ lọc kiểm tra, lưới UI, Excel). `caseset_json_schema()` (`case.py:99`) đổi theo.

Kết luận: cần một cờ **`style_profile ∈ {default, vlxp}`** chạy xuyên suốt **prompt + schema +
export**, không chỉ export. Nguyên tắc bất biến:

> **Profile `default` phải giữ hành vi hiện tại bit-for-bit.** Mọi trường/field/nhánh mới chỉ kích
> hoạt khi `style_profile == "vlxp"`; giá trị mặc định = hành vi cũ.

Phân biệt thuật ngữ: `style_profile` (phong cách đầu ra) **khác** `provider_profile` (cấu hình mô
hình, `models/provider_profile.py`). Không trộn hai khái niệm.

---

## 2. Phase 0 — Trục `style_profile` (nền cho N1–N3)

**Mục tiêu:** đưa cờ profile từ UI xuống tới prompt/schema/export mà chưa đổi hành vi nào.

| Việc | File | Ghi chú |
|---|---|---|
| Thêm cột `style_profile` (mặc định `"default"`) | `app/models/generation.py` + Alembic mới | Không backfill: hàng cũ = default |
| Chọn profile trên màn sinh | `app/web/generate.py`, `templates/` (UI-02) | Dropdown 2 giá trị; mặc định default |
| Truyền cờ qua điều phối | `app/services/generation_service.py` | Đọc từ form → chuyển cho builder/export |
| Nhận cờ ở ba điểm nhánh | `prompt/builder.build()`, `schemas/case.py`, `export_service.build_xlsx()` | Chỉ thêm tham số, chưa rẽ nhánh logic |

**Nghiệm thu:** sinh + xuất với `default` cho kết quả **giống hệt** trước Phase 0 (so bằng
`tests/integration` hiện có). Migration lên/xuống sạch.

---

## 3. Phase 1 — N1 Schema (`app/schemas/case.py`)

**Thêm trường (mặc định-an-toàn):**
- `TestCase.section: str = ""` — vị trí trong cây UI component (dòng section khi các trường case rỗng).
- `CaseSet.case_prefix: str = "TC-"` — prefix mã ở profile vlxp (`DMKH_`, `LGSSO_`…).

**Rẽ nhánh theo profile (không đụng `default`):**
- `code`: profile `default` giữ `CASE_CODE_RE` (`case.py:15`) và validator `_check_code`
  (`case.py:57-63`). Profile `vlxp` dùng regex nới `^<prefix>_\d+$` **hoặc rỗng** (dòng section /
  dòng biến thể).
- `title` được phép rỗng ở dòng biến thể **chỉ khi** vlxp (kỹ thuật ma trận: mục đích rỗng ở dòng 2..N).
- `renumber()` (`case.py:91-96`):
  - `default` → `TC-<nhóm><n>` như cũ.
  - `vlxp` → `<case_prefix><n>`, **bỏ qua dòng section** (section != "" và không có steps/expected).
- `case_type`, `priority`, `data`: **giữ trong schema** (default vẫn dùng), chỉ không xuất ở vlxp.

**caseset_json_schema()** (`case.py:99`): trả lược đồ có `section`/`case_prefix` — vô hại với default
vì mặc định rỗng; đảm bảo provider cũ vẫn validate.

**Nghiệm thu:** `tests/integration/test_providers.py` xanh (schema là đích JSON). Thêm unit test cho
`renumber()` nhánh vlxp: section bị bỏ số, biến thể nối tiếp số.

---

## 4. Phase 2 — N2 Prompt (`app/prompt/`)

**Thêm seed VLXP (không sửa seed cũ):**
- `system_vlxp.md`: văn phong `Kiểm tra <đối tượng/hành vi>`; kỳ vọng **đánh số mirror bước**
  (bước 2 → kỳ vọng 2.1, 2.2), gạch đầu dòng; dữ liệu **nhúng** vào tiền điều kiện/bước; message lỗi
  nguyên văn trong ngoặc kép; chỉ dẫn **trải ma trận** (1 mục đích × N tiền điều kiện → N dòng, dòng
  2..N bỏ trống title).
- `taxonomy_vlxp.md`: cây **section theo component** (Giao diện → Validate → từng control → thuộc
  tính), thay tư duy nhóm A–H bằng cây UI. Giữ nguyên độ phủ E/F/G như giá trị cộng thêm (báo cáo
  mục 5) nhưng diễn đạt theo section.

**Builder:** `builder.py:17-19` + `build()` (`:55-104`) chọn seed theo `style_profile`. Giữ nguyên
`build_group_batch`/`build_group_supplement` (`:124-147`).

**Giữ nguyên** rào tài liệu `DOC_OPEN/DOC_CLOSE` và `UNTRUSTED_NOTICE` (NFR-S7) cho cả hai profile.

**Nghiệm thu:** sinh thử trên 1 fixture BA thật → JSON có `section`, kỳ vọng mirror bước, có ít nhất
một cụm biến thể (title rỗng dòng sau). Kiểm bằng mắt + assert cấu trúc.

---

## 5. Phase 3 — N3 Export (`app/export/` + `scripts/`)

**Template VLXP (tĩnh):**
- `scripts/build_vlxp_template.py` (song song `build_default_template.py`): dựng skeleton dòng 1–11
  (D1 tiêu đề, D2 tên chức năng, D3 prefix, D4–D8 **khối COUNTIF sống**), header 2 tầng dòng 10–11
  (browser × Lần 1/2/3), cột `Kết quả hiện tại` / `Mã lỗi` / `Ghi chú`.
- Đăng ký thành `ExcelTemplate` (DB) **không** `is_default` — không phá mẫu mặc định
  (`export_service.default_template`, `:47-48`).

**Bộ cột VLXP:**
- `default_columns_vlxp.py` (hoặc mở rộng `default_columns.py` theo profile): Mã, Mục đích, Tiền đề,
  Bước, Kỳ vọng, lượt chạy browser, KQ hiện tại, Mã lỗi, Ghi chú — bỏ STT/Nhóm/Dữ liệu/Loại/Ưu tiên.
- Bổ sung alias để `template_mapper.detect()` (`:52-92`) khớp header VLXP không cần sửa mapper.

**Hành vi writer mới (`excel_writer.py`) — chỉ nhánh vlxp:**
- **Dòng section**: `_cell_value` (`:32-57`) + vòng ghi trong `build_xlsx` (`:140-188`) nhận ra
  `section` → ghi 1 dòng chỉ có cột Mục đích, không STT/mã, gộp/định dạng riêng.
- **Formula mã case** thay giá trị chết: ghi công thức `=IF(...,$E$3&"_"&ROW()-...)` vào cột mã.
- **Khối COUNTIF**: `_substitute_header` (`:60-65`) không được biến COUNTIF thành chuỗi — formula
  đặt sẵn trong template, chỉ thay biến tên chức năng/prefix.
- `_trim_leftovers` (`:81-106`) phải chừa khối thống kê + header 2 tầng khi cắt dòng thừa.

**Nhiều sheet:** quy ước tên sheet `<ticket>_<chức năng>` khi xuất workbook nhiều sheet
(`export_service.build_filename`, `:74-84` giữ nguyên cho tên file).

**Nghiệm thu:** build xlsx từ CaseSet mẫu (có section + biến thể) → mở lại bằng openpyxl:
COUNTIF là formula (không phải số), cột mã là formula, dòng section không có mã, header 2 tầng đúng.

---

## 6. Phase 4 — Tài liệu + dọn

- Cập nhật `docs/CODEBASE.md` (thêm `style_profile`, seed vlxp, template vlxp, bộ cột thứ hai).
- Cập nhật `docs/SRS.md` Phụ lục D: ghi rõ **profile vlxp là bộ cột thứ hai**, hợp đồng 12 cột vẫn
  là mặc định (theo cảnh báo báo cáo mục 6).
- Ghi changelog ở `docs/STYLE_REPORT.md` (đóng vòng phân tích → thực thi).
- Không thêm test/doc cho phần thử nghiệm; chỉ test defend hợp đồng mới (renumber vlxp, writer vlxp).

---

## 7. Rủi ro & giảm thiểu

| Rủi ro | Giảm thiểu |
|---|---|
| Sửa `schemas/case.py` chạm 4 chỗ | Mọi field mới mặc định rỗng; chạy full `tests/integration/test_providers.py` sau Phase 1 |
| Prompt vlxp làm tụt độ phủ E/F/G | Giữ chỉ dẫn E/F/G trong `taxonomy_vlxp.md`, diễn đạt theo section |
| openpyxl tính sẵn formula thành giá trị | Ghi chuỗi formula trực tiếp, `$` tuyệt đối; test mở lại kiểm `data_type == 'f'` |
| Dòng section/biến thể phá lưới UI-03 & renumber | Grid và `renumber` bỏ qua dòng không có steps/expected; unit test riêng |
| `_trim_leftovers` xoá nhầm khối COUNTIF | Neo vùng dữ liệu bắt đầu sau header 2 tầng; test số dòng còn lại |

---

## 8. Thứ tự thi công & phụ thuộc

```
Phase 0 (trục style_profile)
   └─ Phase 1 (schema)      ← cần cờ để rẽ nhánh
        ├─ Phase 2 (prompt) ← cần section/case_prefix trong schema làm đích
        └─ Phase 3 (export) ← cần section/prefix/biến thể trong CaseSet để ghi
             └─ Phase 4 (docs + dọn)
```

Phase 2 và Phase 3 **độc lập nhau** sau Phase 1 → có thể làm song song. Hợp đồng chung giữa hai
phase: hình dạng `TestCase.section`, `CaseSet.case_prefix`, và quy ước "dòng biến thể = title rỗng,
dòng section = chỉ có section + không steps/expected" (chốt ở Phase 1).

## 9. Ngoài phạm vi (không làm trong đợt này)

- Không thay mẫu mặc định / không đổi hợp đồng 12 cột SRS Phụ lục D.
- Không thêm provider mới, không đổi `providers/`.
- Không import ngược file `.xlsx` VLXP thành CaseSet (chỉ sinh → xuất theo khuôn).

---

## 10. Trạng thái thực thi (2026-08-27)

Đã hoàn tất P0–P4. Hai điều chỉnh so với kế hoạch, để lại đây cho minh bạch:

1. **Dòng section không lưu thành case giả.** Mỗi `TestCase` mang `section` = đường dẫn cây;
   `excel_writer_vlxp.py` **tự chèn** dòng tiêu đề khi `section` đổi giữa hai case liền nhau. Sạch
   hơn phương án "case rỗng làm tiêu đề" ở §8 — không cần group/mã giả, và `renumber(vlxp)` chỉ
   đánh số các case thật.
2. **Mẫu VLXP là builtin thứ hai theo đường dẫn** (`BUILTIN_VLXP_TEMPLATE_PATH`), không tạo bản
   ghi `excel_template` trong CSDL. Vẫn không `is_default`, không đụng mẫu 12 cột chuẩn.

Chứng cứ: `tests/unit/test_schema.py` (renumber/mã vlxp), `tests/unit/test_export_vlxp.py`
(dòng section, mã công thức, COUNTIF sống); toàn bộ 108 unit test xanh; ruff + mypy sạch ở
`schemas`/`export`. Migration 0009/0010 chain hợp lệ (head = 0010).
