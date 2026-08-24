# Thiết kế giao diện — TestCase Generator

| | |
|---|---|
| **Mã tài liệu** | UI-TCGEN-001 |
| **Phiên bản** | 1.2 |
| **Ngày lập** | 2026-08-24 |
| **Đi kèm** | `docs/SRS.md` v1.4, `docs/DATABASE.md` v1.2, `docs/CODEBASE.md` v1.1 |

> Tài liệu này trả lời: **có những màn hình nào, mỗi màn có gì, bấm vào đâu thì đi đâu, và khi
> không có dữ liệu hoặc có lỗi thì hiện cái gì.**
>
> SRS §6.1 liệt kê màn hình ở mức tên gọi. Tài liệu này đặc tả đủ **15 màn hình + 7 mảnh HTMX**.

---

## 1. Nguyên tắc

| # | Nguyên tắc | Hệ quả cụ thể |
|---|---|---|
| 1 | **Kết xuất ở máy chủ, thay từng mảnh bằng HTMX** | Không có trạng thái ứng dụng nằm ở trình duyệt. Tải lại trang luôn ra đúng dữ liệu thật |
| 2 | **Alpine chỉ giữ trạng thái tạm** | Ô đang sửa, bộ lọc đang bật, modal đang mở. Mọi thứ cần sống sót qua F5 phải đi về máy chủ |
| 3 | **Toàn bộ tiếng Việt** (RB-05, NFR-U1) | Kể cả thông báo lỗi của nhà cung cấp mô hình: dịch phần dẫn nhập, giữ nguyên văn bản gốc ở phần chi tiết |
| 4 | **Mọi lỗi kèm hành động khắc phục** (NFR-U3) | Không có câu "Đã xảy ra lỗi" đứng một mình |
| 5 | **Không có bước biên dịch giao diện** | Không Node, không SCSS. Tệp tĩnh tải sẵn về `app/static/` và commit |
| 6 | **Màn nhỏ nhất hỗ trợ 1366×768** (NFR-U5) | Bảng rộng cuộn ngang trong khung riêng, thân trang không bao giờ cuộn ngang |
| 7 | **QA chưa từng dùng phải xong bộ đầu tiên trong 10 phút** (NFR-U2) | UI-02 là trang đích sau đăng nhập, không có màn chào, không có bước cấu hình bắt buộc trước khi thử |

Không có "bảng điều khiển" (dashboard): QA vào hệ thống để sinh case, không phải để xem biểu đồ.

---

## 2. Bản đồ điều hướng

```
                    ┌──────────────┐
                    │ UI-01 Đăng   │
                    │ nhập         │
                    └──────┬───────┘
                           │ must_change_password?
                  ┌────────┴────────┐
                  ▼ có              ▼ không
        ┌──────────────────┐        │
        │ UI-11 Đổi mật    │────────┤
        │ khẩu bắt buộc    │        │
        └──────────────────┘        │
                                    ▼
    ╔═══════════════════════════════════════════════════════════════╗
    ║  Thanh điều hướng:  [Sinh testcase] [Lịch sử] [Hồ sơ mô hình] ║
    ║                     [Cài đặt] [Quản trị ▾]         [Đăng xuất]║
    ╚═══════════════════════════════════════════════════════════════╝
         │              │              │            │         │
         ▼              ▼              ▼            ▼         ▼
   ┌───────────┐  ┌───────────┐  ┌──────────┐ ┌─────────┐ ┌──────────────┐
   │ UI-02     │  │ UI-04     │  │ UI-09    │ │ UI-05   │ │ Quản trị ▾   │
   │ Sinh      │  │ Lịch sử   │  │ Hồ sơ mô │ │ Cài đặt │ │              │
   │ testcase  │  │           │  │ hình     │ │ của tôi │ │ UI-06 Người  │
   └─────┬─────┘  └─────┬─────┘  └──────────┘ └─────────┘ │ dùng         │
         │              │                                  │ UI-07 Bộ ngữ │
         │  sinh xong   │  mở lại                          │ cảnh         │
         └──────┬───────┘                                  │ UI-12 Taxo-  │
                ▼                                          │ nomy         │
        ┌────────────────┐      ┌──────────────┐           │ UI-08 Mẫu    │
        │ UI-03 Kết quả  │─────▶│ Tải Excel    │           │ Excel        │
        │ (lưới sửa)     │      │ (.xlsx)      │           │ UI-10 Miền   │
        └────────────────┘      └──────────────┘           │ cho phép     │
                │                                          │ UI-13 Nhật ký│
                └──▶ UI-03b chế độ chỉ đọc (được chia sẻ)  │ UI-15 Thống kê│
                                                           └──────────────┘

    UI-14 Trang lỗi (403 / 404 / 500) — chen ngang bất kỳ đường dẫn nào
```

Mọi đường dẫn trừ `/login` đều yêu cầu đã đăng nhập (FR-1.8). Mọi đường dẫn `/admin/*` thêm điều
kiện `is_admin`, kiểm tra **ở tầng server** chứ không chỉ ẩn mục menu (NFR-S8).

---

## 3. Bộ khung chung

Mọi trang dùng chung `templates/base.html`:

```
┌──────────────────────────────────────────────────────────────────────────┐
│ TestCase Generator   Sinh testcase · Lịch sử · Hồ sơ mô hình · Quản trị ▾ │  ← navbar
│                                              Nguyễn Văn A ▾  [Đăng xuất] │
├──────────────────────────────────────────────────────────────────────────┤
│                                                              ┌─────────┐ │
│                        (nội dung trang)                      │ toast   │ │
│                                                              └─────────┘ │
└──────────────────────────────────────────────────────────────────────────┘
```

| Thành phần | Quy ước |
|---|---|
| Navbar | Cố định trên cùng. Mục *Quản trị* chỉ hiện với `is_admin` |
| Vùng nội dung | `container-fluid`, tối đa 1600 px, lề 24 px |
| Toast | Góc trên phải, tự tắt sau 5 giây với thông báo thành công; lỗi **không tự tắt** |
| Nút chính | Một nút `btn-primary` duy nhất trên mỗi màn — hành động chính của màn đó |
| Trạng thái đang chạy | Nút bị khoá + spinner + đổi nhãn (*Đang sinh…*), không dùng lớp phủ toàn trang |

---

## 4. Danh sách màn hình

| Mã | Màn hình | Đường dẫn | Vai trò | Nguồn yêu cầu |
|---|---|---|---|---|
| UI-01 | Đăng nhập | `/login` | Khách | FR-1.1 |
| UI-02 | Sinh testcase | `/` | QA/BA | FR-4, FR-5 |
| UI-03 | Kết quả (lưới sửa) | `/generations/{id}` | QA/BA | FR-6 |
| UI-03b | Xem bản được chia sẻ | `/generations/{id}` (chỉ đọc) | QA/BA | FR-8.6 |
| UI-04 | Lịch sử | `/history` | QA/BA | FR-8 |
| UI-05 | Cài đặt của tôi | `/settings` | QA/BA | FR-2, FR-1.4 |
| UI-06 | QT — Người dùng | `/admin/users` | Quản trị | FR-1.6, FR-9.1 |
| UI-07 | QT — Bộ ngữ cảnh | `/admin/contexts` | Quản trị | FR-3.1..3.5 |
| UI-08 | QT — Mẫu Excel | `/admin/templates` | Quản trị | FR-7.2..7.5 |
| UI-09 | Hồ sơ mô hình | `/profiles` | QA/BA + QT | FR-10 |
| UI-10 | QT — Miền cho phép | `/admin/hosts` | Quản trị | NFR-S9 |
| **UI-11** | Đổi mật khẩu bắt buộc | `/password/change` | Đã đăng nhập | FR-1.9 |
| **UI-12** | QT — Taxonomy | `/admin/taxonomy` | Quản trị | FR-3.6, NFR-M3 |
| **UI-13** | QT — Nhật ký thao tác | `/admin/audit` | Quản trị | FR-9.4 |
| **UI-14** | Trang lỗi | — | Tất cả | CODEBASE §7.4 |
| **UI-15** | QT — Thống kê | `/admin/stats` | Quản trị | FR-9.5 |

---

## 5. Đặc tả từng màn hình

### UI-01 — Đăng nhập

`GET /login` · `POST /login` · Khách

```
              ┌────────────────────────────────────┐
              │        TestCase Generator          │
              │  Sinh testcase từ tài liệu nghiệp  │
              │  vụ                                │
              ├────────────────────────────────────┤
              │  Tên đăng nhập  [                ] │
              │  Mật khẩu       [                ] │
              │                                    │
              │           [    Đăng nhập    ]      │
              └────────────────────────────────────┘
```

| Tình huống | Hiển thị |
|---|---|
| Sai tên hoặc mật khẩu | *Tên đăng nhập hoặc mật khẩu không đúng.* — **không** nói sai cái nào |
| Tài khoản bị khoá (`is_active = false`) | *Tài khoản đã bị khoá. Liên hệ quản trị để mở lại.* |
| Bị khoá tạm (`locked_until`) | *Đăng nhập sai nhiều lần. Thử lại sau N phút.* |
| Đăng nhập được nhưng `must_change_password` | Chuyển thẳng sang UI-11, không cho vào trang nào khác |

Ghi `auth.login_failed` kèm `username`, `ip` (CODEBASE §7.3) — nhưng **không** ghi mật khẩu đã nhập,
kể cả khi sai.

---

### UI-02 — Sinh testcase

`GET /` · `POST /generations` · QA/BA · **trang đích sau khi đăng nhập**

```
┌──────────────────────────────────────────────────────────────────────────┐
│  Sinh testcase                                                           │
├──────────────────────────────────────────────────────────────────────────┤
│  Bộ ngữ cảnh   [ VLXP / VLMS              ▾]  (phiên bản 4)              │
│  Mô hình       [ Claude — key cá nhân     ▾]  [ claude-…          ▾]     │
│                ● Đã kết nối · hỗ trợ ảnh · ép JSON theo lược đồ          │
│                                                                          │
│  Màn hình *    [ Sửa danh mục chương trình đào tạo                     ] │
│  Ticket        [ VLMS-3154        ]                                      │
│                                                                          │
│  Tài liệu nghiệp vụ *                                                    │
│  ┌────────────────────────────────────────────────────────────────────┐  │
│  │ (dán nội dung tại đây)                                             │  │
│  │                                                                    │  │
│  └────────────────────────────────────────────────────────────────────┘  │
│  [📎 yeu-cau-ba.docx ×] [🖼 man-hinh-sua.png ×] [+ Thêm tệp/ảnh]         │
│                                                                          │
│  ▸ Ghi chú riêng cho lần sinh này (không sửa bộ ngữ cảnh gốc)            │
│                                                                          │
│  ⚠ Tài liệu sẽ được gửi tới API của nhà cung cấp mô hình.                │
│                                            ~4.200 token   [ Sinh case ]  │
└──────────────────────────────────────────────────────────────────────────┘
```

| Thành phần | Hành vi |
|---|---|
| Bộ ngữ cảnh | Ô đánh dấu, **chọn nhiều được**. Tri thức ghép theo thứ tự trong danh sách (FR-3.3) |
| Mô hình | Hai ô chọn nối nhau: bộ kết nối → model. Đổi bộ kết nối thì nạp lại ô chọn model (`GET /models`). Nhà cung cấp gắn sẵn **chỉ chọn được**, không gõ tay (FR-2.7); chỉ M2/M3 không liệt kê được model mới hiện ô nhập |
| Chỉ báo khả năng | Đọc từ `provider_profile`: không hỗ trợ ảnh thì **khoá** nút thêm ảnh và ghi lý do (FR-2.8) |
| Ghi chú riêng | Khối gập, mặc định đóng (FR-3.5) |
| Cảnh báo gửi ra ngoài | Chỉ hiện khi hồ sơ trỏ ra Internet; hồ sơ nội bộ (M2/M3) thì đổi thành *Tài liệu chỉ gửi tới điểm cuối nội bộ.* (RR-07) |
| Ước tính token | `POST /estimate-tokens`, kích hoạt sau khi ngừng gõ 500 ms (FR-4.8) |
| Nút Sinh | Khoá khi thiếu trường bắt buộc; bấm xong đổi thành *Đang sinh…* và chuyển sang UI-03 |

Chặn ngay ở giao diện, kèm lý do: tệp > 10 MB, tổng > 50 MB (FR-4.7), định dạng ngoài danh sách,
`.pdf` không có lớp text (FR-4.5 — gợi ý *đính kèm dưới dạng ảnh*).

Chưa có bộ kết nối nào → thay cả biểu mẫu bằng trạng thái rỗng: *Bạn chưa khai báo mô hình nào.*
kèm nút **Thêm bộ kết nối** dẫn sang UI-05.

---

### UI-03 — Kết quả (lưới sửa)

`GET /generations/{id}` · QA/BA · màn hình khó nhất của dự án

**Khi đang sinh:**

```
┌──────────────────────────────────────────────────────────────────────────┐
│  Sửa danh mục chương trình đào tạo · VLMS-3154                           │
│  ⟳ Đang sinh…  Claude · claude-… · 00:37                    [ Huỷ ]      │
└──────────────────────────────────────────────────────────────────────────┘
```

Mảnh này tự hỏi lại mỗi 2 giây (`hx-trigger="every 2s"`) cho tới khi `status` rời khỏi
`pending`/`running`, rồi thay chính nó bằng lưới (FR-5.9).

**Khi xong:**

```
┌──────────────────────────────────────────────────────────────────────────┐
│  Sửa danh mục chương trình đào tạo · VLMS-3154        [ Tải Excel ▾ ]     │
│  47 case · Claude claude-… · ngữ cảnh VLXP v4 · 1.240/8.900 token         │
├──────────────────────────────────────────────────────────────────────────┤
│  ⚠ Nhóm G (Chặn phía server) chưa có case nào — nhóm bắt buộc.           │
│    [ Sinh thêm case cho nhóm G ]                                         │
├──────────────────────────────────────────────────────────────────────────┤
│  Nhóm [tất cả ▾]  Ưu tiên [tất cả ▾]  [🔍 lọc nhanh…]     47/47 case     │
├──┬────────┬──────────────┬──────────────┬───────────┬────────┬─────┬─────┤
│⣿ │ Mã TC  │ Mô tả        │ Tiền điều    │ Các bước  │ KQ mong│ Loại│ Ưu  │
│  │        │              │ kiện         │           │ đợi    │     │ tiên│
├──┴────────┴──────────────┴──────────────┴───────────┴────────┴─────┴─────┤
│ ▼ Nhóm E — Lưu thành công                                    6 case  [+] │
├──┬────────┬──────────────┬──────────────┬───────────┬────────┬─────┬─────┤
│⣿ │ TC-E1  │ Lưu danh mục │ Chuẩn bị một │ 1. Mở màn │ Lưu    │[Bình│[Cao▾]│
│  │        │ thuộc TH2 …  │ danh mục TH2 │ 2. Đổi …  │ thành  │thườ▾│      │
│  │        │              │              │           │ công … │     │ ⧉  🗑│
├──┼────────┼──────────────┼──────────────┼───────────┼────────┼─────┼─────┤
│⣿ │ TC-E2  │ …            │ …            │ …         │ …      │     │      │
├──┴────────┴──────────────┴──────────────┴───────────┴────────┴─────┴─────┤
│ ▼ Nhóm F — Phân quyền và phân miền                           4 case  [+] │
│ …                                                                        │
└──────────────────────────────────────────────────────────────────────────┘
                                              ▸ Tiền điều kiện chung (3)
                                              ▸ Bảng tra thông báo lỗi (7)
                                              ▸ Nhóm đã bỏ qua và lý do (1)
```

| Thành phần | Hành vi |
|---|---|
| Ô sửa | `contenteditable` cho ô văn bản dài, `<input>` cho ô ngắn, `<select>` cho Loại và Ưu tiên (FR-6.2, FR-6.4) |
| Lưu | Rời khỏi ô → `PATCH /cases/{id}` trả về đúng một `<tr>` thay tại chỗ. Đặt `is_edited = true` (FR-6.7) |
| Thêm / nhân bản / xoá | Nút `[+]` ở dòng tiêu đề nhóm; `⧉` và `🗑` ở cuối mỗi dòng (FR-6.3). Xoá có bước xác nhận |
| Đổi thứ tự | Kéo tay cầm `⣿`; thả xong gửi `POST /generations/{id}/reorder` với mảng id, mã case đánh lại theo nhóm (FR-6.5) |
| Lọc | Alpine ẩn/hiện phía client — dữ liệu đã nằm sẵn trên trang, không gọi server (FR-6.6) |
| Cảnh báo nhóm thiếu | Dải đỏ trên đầu khi một trong E/F/G rỗng, kèm nút sinh bổ sung nhóm đó (FR-6.9, FR-5.10) |
| Ba khối gập cuối trang | `general_preconditions`, `error_messages`, `skipped_groups` — sửa được như lưới |
| Tải Excel | Nút đổ xuống: *Excel (.xlsx)* và *Excel + bản .md chi tiết* (FR-7.9). Có nhiều mẫu thì thêm mục chọn mẫu (FR-7.10) |
| Đối chiếu bản gốc | Nút *Xem bản mô hình sinh ra* mở modal so sánh với `original_caseset_json` (FR-6.8, *Có thì tốt*) |

Phím tắt: `Tab` sang ô kế, `Enter` lưu và xuống dòng dưới, `Esc` huỷ sửa ô hiện tại.

Bảng rộng cuộn ngang **trong khung của chính nó**; hai cột đầu (`⣿`, Mã TC) dính trái.

**Khi sinh lỗi** (`status = 'failed'`): thay lưới bằng khối lỗi có thông báo tiếng Việt, khối gập
*Chi tiết kỹ thuật* chứa nguyên văn lỗi của nhà cung cấp (FR-5.11, FR-10.12), JSON thô nếu lỗi là
sai lược đồ (FR-5.3), và hai nút **Thử lại** / **Sửa đầu vào**.

**UI-03b — chế độ chỉ đọc.** Cùng template, khi người xem không phải chủ sở hữu mà là người được
chia sẻ (`generation_share`): ẩn toàn bộ nút sửa/thêm/xoá, giữ nút Tải Excel, thêm dải *Bạn đang xem
bản chia sẻ của <người tạo> — chỉ đọc.*

---

### UI-04 — Lịch sử

`GET /history` · QA/BA

```
┌──────────────────────────────────────────────────────────────────────────┐
│  Lịch sử                       [🔍 tìm theo màn hình hoặc ticket…      ]  │
├────────────┬──────────────────────────┬──────────┬──────────┬───────────┤
│ Thời điểm  │ Màn hình                 │ Ticket   │ Model    │           │
├────────────┼──────────────────────────┼──────────┼──────────┼───────────┤
│ 24/08 15:12│ Sửa danh mục CTĐT        │VLMS-3154 │ claude-… │ 47 case ›│
│ 23/08 09:40│ Tạo ca thi               │VLMS-3160 │ gpt-…    │ ⚠ lỗi   ›│
│ 22/08 16:05│ Danh sách nhân sự        │ —        │ qwen nội…│ 31 case ›│
└────────────┴──────────────────────────┴──────────┴──────────┴───────────┘
                                                        ‹ 1 2 3 ›
```

Chỉ hiện lần sinh **của chính mình** cộng những bản được chia sẻ (đánh dấu bằng huy hiệu *được chia
sẻ*). Tìm kiếm dùng chỉ mục trigram (DATABASE §4). Mỗi dòng có menu: *Mở*, *Chia sẻ*, *Xoá*.

Trạng thái rỗng: *Chưa có lần sinh nào.* + nút **Sinh bộ testcase đầu tiên**.

---

### UI-05 — Cài đặt của tôi

`GET /settings` · QA/BA · hai thẻ: **Bộ kết nối** và **Tài khoản**

```
┌──────────────────────────────────────────────────────────────────────────┐
│  Cài đặt của tôi          [ Bộ kết nối ]  [ Tài khoản ]                  │
├──────────────────────────────────────────────────────────────────────────┤
│  Bộ kết nối mô hình                              [ + Thêm bộ kết nối ]   │
├──────────────────────────┬──────────────┬───────────┬────────────────────┤
│ Tên hiển thị             │ Hồ sơ        │ API key   │                    │
├──────────────────────────┼──────────────┼───────────┼────────────────────┤
│ Claude — key cá nhân ★   │ Anthropic    │ sk-…3f2a  │ [Kiểm tra] ⋯       │
│ Qwen nội bộ — phòng CNTT │ Qwen (chung) │ (không)   │ ● OK 240 ms  ⋯     │
└──────────────────────────┴──────────────┴───────────┴────────────────────┘
```

| Quy tắc | Chi tiết |
|---|---|
| API key | Chỉ hiển thị dạng che `sk-…3f2a` (FR-2.4). Sửa là **nhập lại từ đầu**, không có ô "xem key" |
| Ô key để trống | Hợp lệ khi hồ sơ trỏ tới điểm cuối nội bộ không cần xác thực (FR-2.12) |
| Kiểm tra kết nối | `POST /credentials/{id}/test` → chấm màu + thời gian + thông báo gốc nếu lỗi (FR-2.6) |
| Đặt mặc định | Dấu ★; đặt bản khác thì bản cũ tự bỏ (ràng buộc duy nhất từng phần ở CSDL) |
| Thẻ Tài khoản | Đổi mật khẩu (FR-1.4): mật khẩu hiện tại + mới + nhập lại |

---

### UI-06 — QT — Người dùng

`GET /admin/users` · Quản trị

Bảng: tên đăng nhập · họ tên · vai trò · trạng thái · đăng nhập gần nhất · thao tác.
Thao tác: **Tạo**, **Khoá/Mở khoá**, **Đặt lại mật khẩu**, **Xoá**.

| Tình huống | Hiển thị |
|---|---|
| Đặt lại mật khẩu | Modal hiện mật khẩu tạm **một lần duy nhất** để quản trị đọc cho người dùng; bật `must_change_password` |
| Xoá tài khoản còn lịch sử | Chặn, kèm câu: *Tài khoản này có N lần sinh nên không xoá được. Khoá tài khoản để chặn đăng nhập mà vẫn giữ lịch sử.* (DATABASE §5) |
| Tự khoá chính mình | Chặn, kèm lý do |

---

### UI-07 — QT — Bộ ngữ cảnh

`GET /admin/contexts` · Quản trị

Hai cột: danh sách bộ ngữ cảnh bên trái, trình soạn markdown bên phải (`textarea` + xem trước).
Thao tác: **Tạo**, **Nhân bản**, **Ẩn**, **Lưu thành phiên bản mới**.

Lưu là **chèn một phiên bản mới** (`context_preset_version`), có ô *Sửa gì so với bản trước*. Danh
sách phiên bản nằm ở khối gập bên dưới, mỗi bản xem lại và khôi phục được (FR-3.4). Không có nút
xoá phiên bản.

---

### UI-08 — QT — Mẫu Excel

`GET /admin/templates` · Quản trị

```
┌──────────────────────────────────────────────────────────────────────────┐
│  Mẫu Excel                                          [ + Nạp mẫu mới ]    │
├──────────────────────────────────────────────────────────────────────────┤
│  ★ Mẫu mặc định (cài sẵn)              12/12 cột ánh xạ được   [Xem]     │
│    Mẫu testcase công ty v2.xlsx        10/13 cột ánh xạ được   [Xem] ⋯   │
│    ⚠ 3 cột chưa ánh xạ: "Điều kiện tiên quyết", "Mức độ", "Ghi chú QA"   │
│      → thêm bí danh cho từng cột:                                        │
│        "Điều kiện tiên quyết"  ánh xạ tới  [ Tiền điều kiện        ▾ ]   │
└──────────────────────────────────────────────────────────────────────────┘
```

Nạp mẫu xong hệ thống dò dòng tiêu đề và báo ngay kết quả ánh xạ (FR-7.3, FR-7.4); quản trị bổ sung
bí danh tại chỗ (FR-7.5). Mẫu mặc định **không có nút xoá và không có nút sửa** — chỉ có *Nhân bản*
(FR-7.11).

---

### UI-09 — Hồ sơ mô hình

`GET /profiles` · QA/BA + Quản trị · màn phức tạp nhất về biểu mẫu

```
┌──────────────────────────────────────────────────────────────────────────┐
│  Hồ sơ mô hình                                        [ + Tạo hồ sơ ]    │
│  Mức: ( ) M1 gắn sẵn   ( ) M2 tương thích OpenAI   (•) M3 tuỳ chỉnh      │
├──────────────────────────────────────────────────────────────────────────┤
│  Tên hiển thị   [ Qwen nội bộ — phòng CNTT                            ]  │
│  Phạm vi        (•) Cá nhân   ( ) Dùng chung (chỉ quản trị)              │
│  URL đầy đủ     [ https://llm.noi-bo.vn/v1/chat/completions           ]  │
│  Phương thức    [ POST ▾]   Thời gian chờ [ 120 ] giây   [✓] Xác minh TLS│
│                                                                          │
│  Xác thực       [ Bearer ▾]                                              │
│  Header         [ X-Tenant    ] = [ cnttt          ] [ ] bí mật  [×]     │
│                 [ + Thêm header ]                                        │
│                                                                          │
│  Mẫu payload (JSON, chỉ thay biến — không thực thi mã)                   │
│  ┌────────────────────────────────────────────────────────────────────┐  │
│  │ { "model": "{{model}}",                                            │  │
│  │   "messages": [ {"role":"system","content":"{{system}}"},          │  │
│  │                 {"role":"user","content":"{{user}}"} ],            │  │
│  │   "max_tokens": {{max_tokens}} }                                   │  │
│  └────────────────────────────────────────────────────────────────────┘  │
│  Biến dùng được: {{model}} {{system}} {{user}} {{json_schema}}           │
│                  {{images}} {{max_tokens}} {{temperature}}               │
│                                                                          │
│  Đường dẫn kết quả  [ $.choices[0].message.content                    ]  │
│  Token vào / ra     [ $.usage.prompt_tokens ] [ $.usage.completion_… ]   │
│                                                                          │
│  Khả năng   [ ] Hỗ trợ ảnh   [ ] Ép JSON theo lược đồ                    │
│  Định dạng ảnh [ không hỗ trợ ▾]                                         │
│                                                                          │
│  [ Kiểm tra kết nối ]                       [ Nhân bản ] [ Lưu hồ sơ ]   │
├──────────────────────────────────────────────────────────────────────────┤
│  Kết quả kiểm tra:  HTTP 200 · 1.240 ms                                  │
│  Trích theo đường dẫn → "Xin chào! Tôi có thể giúp gì?"          ✓       │
│  ▸ Thân phản hồi (rút gọn 2 KB)                                          │
└──────────────────────────────────────────────────────────────────────────┘
```

| Quy tắc | Chi tiết |
|---|---|
| Chọn mức | Đổi mức thì **ẩn/hiện** phần biểu mẫu tương ứng — M1 chỉ có tên + model, M2 thêm base URL, M3 hiện toàn bộ (FR-10) |
| Kết quả kiểm tra | Phải đủ 4 thứ: mã HTTP, thời gian, thân phản hồi rút gọn, **giá trị trích được theo đường dẫn** (FR-10.7) |
| Không ép được JSON | Bỏ tick *Ép JSON theo lược đồ* → hiện dải nhắc: *Hệ thống sẽ ép bằng chỉ dẫn trong prompt rồi tự kiểm tra lược đồ. Chất lượng có thể thấp hơn.* (FR-10.6) |
| URL ngoài danh sách cho phép | Chặn khi lưu, nêu rõ miền bị từ chối và mời liên hệ quản trị (NFR-S9, AC-S4) |
| Header bí mật | Tick *bí mật* → giá trị hiển thị dạng che và không ghi log (NFR-S10) |
| Xuất / nhập | Nút *Xuất JSON* và *Nhập JSON*, **không kèm API key** (FR-10.11) |

---

### UI-10 — QT — Miền cho phép

`GET /admin/hosts` · Quản trị

Bảng: mẫu (miền hoặc CIDR) · loại · ghi chú · trạng thái · người thêm · thời điểm.
Thêm mới có xác nhận **hai bước** khi mẫu trỏ tới dải nội bộ, kèm cảnh báo rủi ro SSRF.

Dải bị chặn cứng — `127.0.0.0/8`, `::1`, `169.254.169.254` — hiện ở khối riêng phía trên, chỉ đọc,
kèm giải thích vì sao (NFR-S9).

---

### UI-11 — Đổi mật khẩu bắt buộc

`GET/POST /password/change` · Người đã đăng nhập có `must_change_password = true`

Biểu mẫu tối giản: mật khẩu mới + nhập lại. **Không có navbar, không có đường thoát** — mọi đường
dẫn khác đều chuyển hướng về đây cho tới khi đổi xong. Sau khi lưu: xoá cờ, đặt
`password_changed_at`, ghi nhật ký, chuyển về UI-02.

---

### UI-12 — QT — Taxonomy

`GET /admin/taxonomy` · Quản trị

Một tài liệu markdown duy nhất, có phiên bản (`taxonomy_version`). Bố cục như UI-07 nhưng không có
danh sách bên trái. Trên trình soạn có dải nhắc:

> Đây là bộ luật liệt kê case dùng cho **mọi** lần sinh. Sửa sai ở đây làm hỏng chất lượng đầu ra
> của cả hệ thống. Mỗi lần lưu tạo một phiên bản mới, khôi phục lại được.

Bảng phiên bản bên dưới cho **xem khác biệt** với bản đang dùng và **khôi phục**.

---

### UI-13 — QT — Nhật ký thao tác

`GET /admin/audit` · Quản trị

Bảng: thời điểm · người dùng · thao tác · đối tượng · kết quả · IP · mã request.
Bộ lọc: khoảng thời gian, người dùng, tên thao tác, chỉ hiện thất bại.

Ba loại thao tác tô màu cảnh báo vì là tín hiệu an ninh: `auth.login_failed`, `url_guard.blocked`,
và mọi dòng `result = failure` (CODEBASE §7.6).

Dưới bảng ghi rõ: *Nhật ký giữ N ngày theo cấu hình `AUDIT_RETENTION_DAYS`.*

---

### UI-14 — Trang lỗi

Không có đường dẫn riêng — thay thế nội dung khi có lỗi.

```
              ┌────────────────────────────────────────────┐
              │              Không tìm thấy trang          │
              │  Đường dẫn bạn mở không tồn tại hoặc đã bị │
              │  xoá.                                      │
              │                                            │
              │  Mã tra cứu:  9f3c1a24-…                  │
              │  Đọc mã này cho người quản trị khi báo lỗi.│
              │                                            │
              │             [ Về trang Sinh testcase ]     │
              └────────────────────────────────────────────┘
```

| Mã | Câu hiển thị |
|---|---|
| 403 | *Bạn không có quyền xem nội dung này.* |
| 404 | *Đường dẫn bạn mở không tồn tại hoặc đã bị xoá.* |
| 500 | *Hệ thống gặp sự cố. Sự việc đã được ghi lại.* |

`request_id` **bắt buộc** hiện trên cả ba (CODEBASE §7.4) — không có nó thì cơ chế truy vết log
không dùng được, vì QA không có cách nào nói cho dev biết phải tìm dòng log nào.

---

### UI-15 — QT — Thống kê

`GET /admin/stats` · Quản trị · *Có thì tốt* (FR-9.5)

Hai bảng: số lần sinh theo người dùng, số lần sinh theo tháng. Kèm tỷ lệ thất bại và tổng token
theo model — đủ để trả lời *model nào đang được dùng và có ổn không* (RR-03).

Dùng bảng, không dùng biểu đồ: thêm thư viện biểu đồ chỉ để vẽ hai dãy số là không đáng.

---

## 6. Mảnh HTMX

| Mảnh | Đường dẫn | Kích hoạt | Thay vào |
|---|---|---|---|
| Trạng thái sinh | `GET /generations/{id}/status` | `every 2s` khi đang chạy | Chính nó, rồi thành lưới khi xong |
| Lưới case | `GET /generations/{id}/grid` | Sau khi sinh, sau khi sinh bổ sung nhóm | Khối lưới |
| Một dòng case | `PATCH /cases/{id}` | Rời khỏi ô đang sửa | Đúng một `<tr>` |
| Cảnh báo độ phủ | `GET /generations/{id}/coverage` | Sau mỗi thay đổi lưới | Dải cảnh báo trên đầu |
| Danh sách model | `GET /models?credential_id=` | Đổi bộ kết nối | Ô chọn model |
| Kết quả kiểm tra kết nối | `POST /credentials/{id}/test` · `POST /profiles/{id}/test` | Bấm nút | Khối kết quả |
| Ước tính token | `POST /estimate-tokens` | Ngừng gõ 500 ms | Nhãn số token |

Quy ước: mảnh HTMX trả về **HTML**, không trả JSON. Mọi mảnh nằm ở `templates/partials/` và phải
dựng được độc lập — không mảnh nào giả định biến chỉ có ở trang cha.

---

## 7. Quy ước thành phần

| Đối tượng | Cách hiển thị |
|---|---|
| Độ ưu tiên | `Cao` đỏ · `Trung bình` vàng · `Thấp` xám |
| Loại case | `Bình thường` xanh nhạt · `Bất thường` đỏ nhạt · `Biên` xanh dương nhạt |
| Nhóm case | Huy hiệu chữ A–H; **E, F, G in đậm** vì là nhóm bắt buộc |
| Trạng thái lần sinh | `pending` xám · `running` xanh dương + spinner · `done` xanh lá · `failed` đỏ · `cancelled` xám |
| Kết quả kiểm tra kết nối | Chấm tròn: xanh OK · đỏ lỗi · xám chưa kiểm tra |
| API key | Luôn dạng `sk-…3f2a`. **Không có** nút hiện key ở bất kỳ đâu |
| Bảng dài | Tiêu đề dính trên, cuộn trong khung riêng |
| Xoá | Luôn có bước xác nhận nêu rõ **xoá cái gì và mất gì** |

Chuỗi hiển thị đặt trong template hoặc hằng số đầu module, không rải giữa logic (CODEBASE §6).

---

## 8. Thông báo và lỗi

Ba tầng, không trộn lẫn:

| Tầng | Dùng khi | Cách hiện |
|---|---|---|
| Toast | Thao tác xong, không cản trở | Góc trên phải, thành công tự tắt sau 5 giây |
| Dải trong trang | Cảnh báo cần đọc trước khi làm tiếp | Trên đầu vùng nội dung, không tự tắt |
| Trang lỗi | Không hiển thị được nội dung | UI-14 |

Khuôn thông báo lỗi (NFR-U3): **chuyện gì xảy ra → vì sao → làm gì tiếp**.

| Tình huống | Câu hiển thị |
|---|---|
| Hết hạn mức của nhà cung cấp | *Nhà cung cấp báo đã hết hạn mức. Thử lại sau, hoặc đổi sang bộ kết nối khác.* + chi tiết gốc ở khối gập |
| API key sai | *API key không được chấp nhận. Kiểm tra lại key ở Cài đặt của tôi.* |
| Model không tồn tại | *Model "…" không tồn tại ở nhà cung cấp này. Chọn lại model.* |
| JSON sai lược đồ sau khi thử lại | *Mô hình trả về dữ liệu không đúng cấu trúc sau 2 lần thử. Xem JSON thô bên dưới để không mất công.* |
| Điểm cuối bị chặn | *Địa chỉ "…" không nằm trong danh sách miền được phép gọi. Liên hệ quản trị để bổ sung.* |
| Tệp quá lớn | *Tệp "…" nặng N MB, vượt giới hạn 10 MB mỗi tệp.* |
| PDF không có lớp text | *Tệp PDF này là bản quét, không trích được chữ. Hãy đính kèm dưới dạng ảnh.* |
| Phiên hết hạn | *Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục.* — giữ nguyên công đang sửa nếu có |

Lỗi từ nhà cung cấp mô hình **luôn kèm nguyên văn** ở khối gập *Chi tiết kỹ thuật* (FR-5.11,
FR-10.12) — nhưng đã đi qua bộ che bí mật trước khi hiển thị (NFR-S2).

---

## 9. Tệp tĩnh và cấu trúc template

Toàn bộ tải sẵn về `app/static/`, commit vào repo, **không lấy từ CDN** (SRS §10.5):

| Thư viện | Kích thước | Dùng cho |
|---|---|---|
| Bootstrap 5.3 (CSS + bundle JS) | ~310 KB | Bố cục, biểu mẫu, modal, toast |
| Bootstrap Icons | ~120 KB | Biểu tượng |
| HTMX 2 | ~14 KB | Thay mảnh giao diện |
| Alpine.js 3 | ~15 KB | Trạng thái tạm của lưới |

Không dùng bộ giao diện quản trị dựng sẵn (AdminLTE, Tabler…): chúng khởi tạo component lúc
`DOMContentLoaded`, trong khi HTMX thay DOM **sau** thời điểm đó — mọi mảnh mới sẽ mất component và
phải chữa bằng cách rải `htmx:afterSwap` khắp nơi. Dự án chỉ có 15 màn hầu hết là biểu mẫu và bảng,
phần Bootstrap thật sự dùng tới nằm gọn trong navbar, card, table, form, modal, toast, badge.

```
app/templates/
├── base.html                  # navbar, vùng toast, nạp tệp tĩnh
├── auth/login.html            # UI-01
├── auth/password_change.html  # UI-11
├── generate/new.html          # UI-02
├── generate/result.html       # UI-03 (+ chế độ chỉ đọc UI-03b)
├── history/list.html          # UI-04
├── settings/index.html        # UI-05
├── profiles/list.html         # UI-09
├── profiles/form.html         # UI-09 biểu mẫu
├── admin/users.html           # UI-06
├── admin/contexts.html        # UI-07
├── admin/taxonomy.html        # UI-12
├── admin/templates.html       # UI-08
├── admin/hosts.html           # UI-10
├── admin/audit.html           # UI-13
├── admin/stats.html           # UI-15
├── errors/error.html          # UI-14, dùng chung 403/404/500
└── partials/
    ├── case_grid.html         ├── case_row.html
    ├── generation_status.html ├── coverage_warning.html
    ├── model_select.html      ├── connection_test.html
    └── token_estimate.html
```

---

## 10. Khả năng dùng và responsive

| Yêu cầu | Cách đáp ứng |
|---|---|
| 1366×768 trở lên (NFR-U5) | Bố cục một cột; bảng rộng cuộn trong khung riêng, thân trang không cuộn ngang |
| Không mất công sửa khi tải lại (NFR-U4) | Mọi thay đổi trên lưới ghi thẳng vào CSDL khi rời ô; không dựa vào `localStorage` |
| Mất mạng tạm thời | HTMX lỗi mạng → giữ nguyên nội dung ô, hiện toast *Chưa lưu được — sẽ thử lại* và thử lại một lần |
| Bàn phím | Toàn bộ thao tác trên lưới làm được bằng bàn phím; thứ tự `Tab` đi theo thứ tự đọc |
| Nhãn | Mọi ô nhập có `<label>` gắn đúng `for`; nút chỉ có biểu tượng phải có `aria-label` |
| Tương phản | Không dùng màu làm **nguồn thông tin duy nhất**: trạng thái luôn có chữ kèm màu |

Không hỗ trợ điện thoại: công cụ dùng để soạn tài liệu testcase trên máy tính, tối ưu cho màn nhỏ
là công sức đổ vào tình huống không xảy ra.

---

## 11. Truy vết yêu cầu → màn hình

| Yêu cầu (SRS) | Màn hình |
|---|---|
| FR-1 Xác thực và tài khoản | UI-01, UI-05 (thẻ Tài khoản), UI-06, UI-11 |
| FR-2 Nhà cung cấp và API key | UI-05, UI-09 |
| FR-3 Bộ ngữ cảnh, Taxonomy | UI-02 (chọn + ghi chú riêng), UI-07, UI-12 |
| FR-4 Nạp tài liệu | UI-02 |
| FR-5 Sinh testcase | UI-02, UI-03 |
| FR-6 Lưới sửa | UI-03 |
| FR-7 Xuất Excel | UI-03 (nút tải), UI-08 |
| FR-8 Lịch sử | UI-04, UI-03b |
| FR-9 Quản trị | UI-06, UI-07, UI-08, UI-10, UI-12, UI-13, UI-15 |
| FR-10 Mô hình tuỳ chỉnh | UI-09, UI-10 |
| NFR-S2, S10 (che bí mật) | UI-05, UI-09 |
| NFR-U3 (lỗi có hành động khắc phục) | §8 của tài liệu này |
| CODEBASE §7.4 (mã request) | UI-14 |

---

## 12. Năm màn hình đã đưa ngược vào SRS

Năm màn dưới đây thiếu trong SRS §6.1 bản 1.2 và **đã bổ sung vào SRS v1.3**. Ghi lại ở đây để giữ
lý do, không phải việc còn tồn.

| Mã | Màn hình | Vì sao thiếu nó là hỏng | Yêu cầu tương ứng |
|---|---|---|---|
| UI-11 | Đổi mật khẩu bắt buộc | Quản trị đặt lại mật khẩu (FR-1.6) nhưng không có gì buộc người dùng đổi → mật khẩu tạm sống mãi | FR-1.9 |
| UI-12 | QT — Taxonomy | Sửa bộ luật A–H không được đòi triển khai lại; SRS gộp nhầm vào UI-07 | FR-3.6, FR-3.7 |
| UI-13 | QT — Nhật ký thao tác | FR-9.4 nói nhật ký xem được trên giao diện nhưng không cấp màn nào | FR-9.4 |
| UI-14 | Trang lỗi có mã request | CODEBASE §7.4 xây cả cơ chế truy vết quanh mã này mà không có chỗ hiện nó ra | — |
| UI-15 | QT — Thống kê | FR-9.5 (*Có thì tốt*) không có màn tương ứng | FR-9.5 |

UI-03b cũng đã ghi rõ trong SRS §6.1 là **một chế độ của UI-03**, không phải màn riêng (FR-8.6).

---

## Phụ lục — Lịch sử sửa đổi

| Phiên bản | Ngày | Nội dung | Người sửa |
|---|---|---|---|
| 1.0 | 2026-08-24 | Bản đầu: 15 màn hình + 7 mảnh HTMX, quy ước thành phần và thông báo lỗi; chốt Bootstrap 5.3 thuần và lưới tự dựng | |
| 1.2 | 2026-08-25 | UI-02: bộ ngữ cảnh thành ô đánh dấu chọn nhiều; ô model thành ô chọn với nhà cung cấp gắn sẵn | |
| 1.1 | 2026-08-24 | §12 chuyển từ *việc còn tồn* sang *đã đưa vào SRS v1.3*; cập nhật tham chiếu tài liệu đi kèm | |
