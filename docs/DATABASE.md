# Thiết kế cơ sở dữ liệu — TestCase Generator

| | |
|---|---|
| **Mã tài liệu** | DB-TCGEN-001 |
| **Phiên bản** | 1.2 |
| **Ngày lập** | 2026-08-24 |
| **Đi kèm** | `docs/SRS.md` v1.4, `docs/CODEBASE.md` v1.1, `docs/ARCHITECTURE.md` v1.0, `docs/UI.md` v1.1 |
| **Hệ quản trị** | PostgreSQL 16 |

> Tài liệu này là **hợp đồng vật lý** của lớp dữ liệu: bảng nào, cột gì, kiểu gì, ràng buộc gì,
> xoá thì cái gì chết theo, dữ liệu sống bao lâu. Alembic viết theo đúng đây.
>
> SRS §5 nói **cần lưu gì** (mức nghiệp vụ); tài liệu này nói **lưu thế nào**. Hai bên lệch nhau
> thì SRS thắng về phạm vi, tài liệu này thắng về hình dạng cột.

---

## 1. Nguyên tắc

Bảy quy ước áp dụng cho mọi bảng, không có ngoại lệ:

| # | Quy ước | Lý do |
|---|---|---|
| 1 | Khoá chính là `id bigint GENERATED ALWAYS AS IDENTITY` | Không dùng khoá tự nhiên: `username`, `name` đều đổi được |
| 2 | Mọi mốc thời gian là `timestamptz`, lưu theo **UTC** | Máy chủ, container và trình duyệt lệch múi giờ; `timestamp` trần là nguồn lỗi âm thầm |
| 3 | Tập giá trị đóng dùng `text` + `CHECK`, **không** dùng `ENUM` của PostgreSQL | Thêm một giá trị vào `ENUM` là một migration khoá bảng và không lùi được; `CHECK` sửa nhẹ nhàng |
| 4 | Mọi bảng có `created_at`; bảng nào sửa được thì thêm `updated_at` | Truy vết tối thiểu, không phải bàn cãi từng bảng |
| 5 | Danh sách và cấu trúc lồng dùng `jsonb`, **không** dùng mảng của PostgreSQL | `jsonb` có toán tử, chỉ mục GIN, và khớp thẳng với Pydantic |
| 6 | Ràng buộc "chỉ một bản mặc định" ép bằng **chỉ mục duy nhất từng phần**, không ép ở tầng service | Hai request đồng thời lách được kiểm tra ở service; không lách được chỉ mục |
| 7 | Dữ liệu người dùng đã sinh **không xoá cứng theo dây chuyền từ tài khoản** | Xoá một tài khoản không được làm bốc hơi lịch sử kiểm thử của cả nhóm |

Phần mở rộng cần bật: `pg_trgm` (tìm kiếm lịch sử theo tên màn hình/ticket — FR-8.2).

---

## 2. Sơ đồ quan hệ

```
                         ┌───────────────────────┐
                         │        user           │
                         └───────────────────────┘
                            │        │        │
        ┌───────────────────┘        │        └───────────────────┐
        │ 1:n                        │ 1:n                        │ 1:n
        ▼                            ▼                            ▼
┌────────────────┐          ┌────────────────┐          ┌────────────────┐
│ api_credential │          │   generation   │          │   audit_log    │
└────────────────┘          └────────────────┘          └────────────────┘
        │ n:1                 │    │    │    │
        ▼                     │    │    │    └──1:n──▶ ┌──────────────────┐
┌────────────────────┐        │    │    │              │ generation_share │
│  provider_profile  │◀───────┘    │    │              └──────────────────┘
└────────────────────┘  n:1        │    │
        │                          │    └──1:n──▶ ┌────────────────┐
        │ (URL phải khớp)          │              │ uploaded_file  │
        ▼                          │              └────────────────┘
┌──────────────────────┐           │ 1:n
│  allowed_model_host  │           ▼
└──────────────────────┘  ┌──────────────────┐
                          │ generation_case  │
                          └──────────────────┘

    generation ──1:n──▶ generation_context ──n:1──▶ context_preset_version
                                                  └──n:1──▶ context_preset
    generation ──n:1──▶ taxonomy_version

    excel_template   (độc lập; đúng một bản is_builtin, đúng một bản is_default)
```

Ba quan hệ đáng chú ý:

- `generation` **không** trỏ thẳng tới `context_preset` mà trỏ tới **một phiên bản** của nó
  (FR-3.4). Sửa bộ ngữ cảnh hôm nay không được làm sai lệch cách đọc kết quả sinh hôm qua.
- `generation` giữ **cả** `provider_profile_id` **và** `provider_snapshot` — xoá hồ sơ mô hình
  không được làm hỏng lịch sử (§3.7).
- `uploaded_file` tách khỏi `generation` để có chỗ bám cho `expires_at` (FR-8.7).

---

## 3. Từ điển bảng

Ký hiệu: **PK** khoá chính · **FK** khoá ngoại · **U** thuộc ràng buộc duy nhất.

### 3.1. `user` — tài khoản

| Cột | Kiểu | Null | Mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `bigint` PK | ✗ | identity | |
| `username` | `text` U | ✗ | | Tên đăng nhập. `CHECK` khớp `^[a-z0-9._-]{3,64}$` |
| `password_hash` | `text` | ✗ | | bcrypt cost ≥ 12 (NFR-S3). **Không bao giờ** chứa mật khẩu rõ |
| `full_name` | `text` | ✗ | | Họ tên hiển thị |
| `is_admin` | `boolean` | ✗ | `false` | Vai trò quản trị (FR-1.5) |
| `is_active` | `boolean` | ✗ | `true` | `false` = bị khoá, không đăng nhập được (FR-1.6) |
| `must_change_password` | `boolean` | ✗ | `false` | Bật khi quản trị đặt lại mật khẩu; buộc đổi ở lần đăng nhập kế tiếp |
| `failed_login_count` | `integer` | ✗ | `0` | Đếm lần đăng nhập sai liên tiếp; về `0` khi vào được |
| `locked_until` | `timestamptz` | ✓ | | Khoá tạm sau nhiều lần sai. `NULL` = không khoá |
| `password_changed_at` | `timestamptz` | ✓ | | Mốc đổi mật khẩu gần nhất |
| `last_login_at` | `timestamptz` | ✓ | | Đăng nhập thành công gần nhất |
| `created_at` | `timestamptz` | ✗ | `now()` | |
| `updated_at` | `timestamptz` | ✗ | `now()` | |

Không có bảng phiên đăng nhập: phiên nằm trong cookie có ký (`SessionMiddleware` + `itsdangerous`),
CSDL không cần biết.

### 3.2. `provider_profile` — hồ sơ mô hình (FR-10)

| Cột | Kiểu | Null | Mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `bigint` PK | ✗ | identity | |
| `owner_user_id` | `bigint` FK → `user` | ✓ | | Chủ sở hữu. **`NULL` = hồ sơ dùng chung** do quản trị tạo (FR-10.8) |
| `name` | `text` | ✗ | | Tên hiển thị, ví dụ *Qwen nội bộ — phòng CNTT* |
| `kind` | `text` | ✗ | | `builtin` \| `openai_compatible` \| `custom` |
| `builtin_code` | `text` | ✓ | | `anthropic` \| `openai` \| `gemini` \| `opencode_zen` \| `opencode_go` \| `opencode_zen_claude`. Bắt buộc khi `kind = 'builtin'` |
| `endpoint_url` | `text` | ✓ | | URL đầy đủ. Bắt buộc khi `kind = 'custom'` (FR-10.2) |
| `http_method` | `text` | ✗ | `'POST'` | `POST` \| `GET` |
| `headers_json` | `jsonb` | ✗ | `'[]'` | Mảng `{name, value, is_secret}`. `is_secret = true` → che khi hiển thị và khi ghi log (NFR-S10) |
| `auth_mode` | `text` | ✗ | `'bearer'` | `bearer` \| `header` \| `query` \| `none` |
| `auth_param_name` | `text` | ✓ | | Tên header hoặc tham số truy vấn khi `auth_mode ∈ (header, query)` |
| `payload_template` | `jsonb` | ✓ | | Mẫu payload có biến `{{model}}`, `{{system}}`… Chỉ **thay biến**, không thực thi (FR-10.3) |
| `response_path` | `text` | ✓ | | Đường dẫn JSON tới nội dung trả về, mặc định `$.choices[0].message.content` (FR-10.4) |
| `usage_path_json` | `jsonb` | ✓ | | `{"token_in": "$…", "token_out": "$…"}` |
| `image_format` | `text` | ✗ | `'none'` | `openai_image_url` \| `anthropic_base64` \| `gemini_inline_data` \| `none` (FR-10.5) |
| `supports_vision` | `boolean` | ✗ | `false` | Ẩn phần đính ảnh trên giao diện khi `false` (FR-2.8) |
| `supports_json_schema` | `boolean` | ✗ | `false` | `false` → bật chế độ ép JSON dự phòng (FR-10.6) |
| `default_model` | `text` | ✓ | | Model chọn sẵn khi tạo bộ kết nối |
| `models_json` | `jsonb` | ✗ | `'[]'` | Danh sách model cho ô chọn (FR-2.14). Dùng khi không gọi được API liệt kê — ô chọn không bao giờ được rỗng |
| `timeout_s` | `integer` | ✗ | `120` | `CHECK BETWEEN 5 AND 600` |
| `max_tokens` | `integer` | ✗ | `16000` | Hạn mức token cho một lượt sinh. Model suy luận tính cả phần nghĩ vào đây, trần lại khác nhau theo nhà cung cấp — nên để theo hồ sơ (FR-10.6) |
| `groups_per_call` | `integer` | ✗ | `0` | Số nhóm A–H xin trong một lượt gọi. `0` = cả tám nhóm một lượt; 1–2 cho model nghĩ nhiều để đầu ra mỗi lượt không chạm trần (FR-5.10) |
| `verify_tls` | `boolean` | ✗ | `true` | Tắt cho gateway nội bộ dùng chứng chỉ tự ký |
| `is_seeded` | `boolean` | ✗ | `false` | Hồ sơ do hệ thống nạp sẵn: sửa được nhưng **không xoá được** |
| `created_by` | `bigint` FK → `user` | ✓ | | |
| `created_at` | `timestamptz` | ✗ | `now()` | |
| `updated_at` | `timestamptz` | ✗ | `now()` | |

Ràng buộc chéo cột:

```sql
CHECK (kind <> 'builtin' OR builtin_code IS NOT NULL)
CHECK (kind <> 'custom'  OR (endpoint_url IS NOT NULL
                             AND payload_template IS NOT NULL
                             AND response_path IS NOT NULL))
CHECK (auth_mode NOT IN ('header','query') OR auth_param_name IS NOT NULL)
```

`headers_json` là **mảng** chứ không phải đối tượng: HTTP cho phép trùng tên header, và thứ tự khai
báo cần giữ nguyên để người dùng đối chiếu với tài liệu API của họ.

### 3.3. `api_credential` — bộ thông tin kết nối của từng người (FR-2)

| Cột | Kiểu | Null | Mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `bigint` PK | ✗ | identity | |
| `user_id` | `bigint` FK → `user` U | ✗ | | Chủ sở hữu. Không ai khác đọc được, kể cả quản trị (FR-2.5) |
| `provider_profile_id` | `bigint` FK → `provider_profile` | ✗ | | Hồ sơ mô hình được dùng (FR-2.11) |
| `label` | `text` U | ✗ | | Tên hiển thị do người dùng đặt (FR-2.13) |
| `base_url` | `text` | ✓ | | Chỉ dùng cho `kind = 'openai_compatible'` |
| `api_key_encrypted` | `text` | ✓ | | Fernet, đầu ra base64. **`NULL` là hợp lệ** khi điểm cuối nội bộ không cần xác thực (FR-2.12) |
| `api_key_hint` | `text` | ✓ | | 4 ký tự cuối của key, để hiển thị dạng `sk-…3f2a`. **Không** đủ để tái tạo key |
| `model` | `text` | ✓ | | Model mặc định của bộ kết nối này |
| `is_default` | `boolean` | ✗ | `false` | Tối đa một bản `true` cho mỗi người (FR-2.9) |
| `last_check_at` | `timestamptz` | ✓ | | Lần bấm "Kiểm tra kết nối" gần nhất (FR-2.6) |
| `last_check_ok` | `boolean` | ✓ | | Kết quả lần kiểm tra gần nhất |
| `last_check_message` | `text` | ✓ | | Thông báo gốc của lần kiểm tra, **đã qua bộ che** trước khi ghi |
| `created_at` | `timestamptz` | ✗ | `now()` | |
| `updated_at` | `timestamptz` | ✗ | `now()` | |

`api_key_encrypted` là cột duy nhất trong toàn CSDL chứa bí mật của người dùng. Chỉ
`security/crypto.py` được giải mã, và chỉ `providers/registry.py` được gọi hàm giải mã
(CODEBASE §6).

### 3.4. `allowed_model_host` — danh sách miền cho phép (UI-10, NFR-S9)

| Cột | Kiểu | Null | Mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `bigint` PK | ✗ | identity | |
| `pattern` | `text` U | ✗ | | Tên miền (`llm.noi-bo.vn`, `*.noi-bo.vn`) hoặc dải CIDR (`10.20.0.0/16`) |
| `kind` | `text` | ✗ | | `domain` \| `cidr` |
| `note` | `text` | ✓ | | Ai xin mở, để làm gì |
| `is_active` | `boolean` | ✗ | `true` | Tắt tạm mà không mất bản ghi |
| `created_by` | `bigint` FK → `user` | ✓ | | |
| `created_at` | `timestamptz` | ✗ | `now()` | |

Bảng này là **nguồn sự thật lúc chạy**. Biến môi trường `ALLOWED_MODEL_HOSTS` chỉ còn vai trò
**giá trị hạt giống lần cài đầu** (§8) — nếu để nguyên là biến môi trường thì mỗi lần mở thêm một
miền phải khởi động lại container, trong khi SRS đã hứa có màn quản trị UI-10.

Bảng chỉ nói *cho phép cái gì*. Việc **phân giải tên miền rồi mới đối chiếu IP** và chặn
`127.0.0.0/8`, `::1`, `169.254.169.254` nằm ở `providers/url_guard.py`, không ở CSDL.

### 3.5. `context_preset` — bộ ngữ cảnh dự án (FR-3)

| Cột | Kiểu | Null | Mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `bigint` PK | ✗ | identity | |
| `name` | `text` U | ✗ | | Ví dụ *VLXP / VLMS* |
| `description` | `text` | ✓ | | Một dòng mô tả cho danh sách chọn |
| `is_active` | `boolean` | ✗ | `true` | `false` = ẩn khỏi danh sách chọn, lịch sử cũ vẫn đọc được |
| `is_seeded` | `boolean` | ✗ | `false` | Bản VLXP cài sẵn (FR-3.2): sửa được, không xoá được |
| `created_by` | `bigint` FK → `user` | ✓ | | |
| `created_at` | `timestamptz` | ✗ | `now()` | |
| `updated_at` | `timestamptz` | ✗ | `now()` | |

Nội dung markdown **không** nằm ở bảng này mà ở bảng phiên bản bên dưới.

### 3.6. `context_preset_version` — phiên bản bộ ngữ cảnh (FR-3.4)

| Cột | Kiểu | Null | Mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `bigint` PK | ✗ | identity | |
| `context_preset_id` | `bigint` FK → `context_preset` U | ✗ | | |
| `version_no` | `integer` U | ✗ | | Tăng dần từ 1 trong phạm vi một bộ ngữ cảnh |
| `content_md` | `text` | ✗ | | Nội dung markdown |
| `change_note` | `text` | ✓ | | Sửa gì so với bản trước |
| `is_current` | `boolean` | ✗ | `false` | Đúng một bản `true` cho mỗi bộ ngữ cảnh |
| `created_by` | `bigint` FK → `user` | ✓ | | |
| `created_at` | `timestamptz` | ✗ | `now()` | |

**Bảng chỉ thêm, không sửa.** Lệnh `UPDATE` duy nhất được phép là đổi cờ `is_current`. Sửa bộ ngữ
cảnh = chèn một dòng mới với `version_no + 1`. Đây là điều kiện để giai đoạn 2 của SRS (§8) so sánh
được chất lượng đầu ra giữa các bản ngữ cảnh — mất phiên bản cũ là mất khả năng đối chứng.

### 3.7. `taxonomy_version` — bộ luật liệt kê case (FR-3.6, NFR-M3)

| Cột | Kiểu | Null | Mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `bigint` PK | ✗ | identity | |
| `version_no` | `integer` U | ✗ | | Tăng dần từ 1 |
| `content_md` | `text` | ✗ | | Bộ luật nhóm A–H dạng markdown (SRS Phụ lục B) |
| `change_note` | `text` | ✓ | | |
| `is_current` | `boolean` | ✗ | `false` | Đúng một bản `true` trong toàn bảng |
| `created_by` | `bigint` FK → `user` | ✓ | | |
| `created_at` | `timestamptz` | ✗ | `now()` | |

Chỉ có **một** taxonomy trong hệ thống nên không cần bảng cha, chỉ cần bảng phiên bản. Taxonomy phải
nằm ở CSDL chứ không phải file `prompt/taxonomy.md` trong image: NFR-M3 nói sửa bộ luật không được
đòi triển khai lại. File trong repo là **giá trị hạt giống**, không phải nguồn sự thật lúc chạy.

### 3.8. `generation` — một lần sinh testcase (FR-5, FR-8)

| Cột | Kiểu | Null | Mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `bigint` PK | ✗ | identity | |
| `user_id` | `bigint` FK → `user` | ✗ | | Người tạo |
| `screen_name` | `text` | ✗ | | Tên màn hình/chức năng (FR-4.10) |
| `ticket` | `text` | ✓ | | Ví dụ `VLMS-3154` |
| `status` | `text` | ✗ | `'pending'` | `pending` \| `running` \| `done` \| `failed` \| `cancelled` |
| `context_preset_version_id` | `bigint` FK → `context_preset_version` | ✓ | | **Phiên bản** ngữ cảnh đã dùng |
| `taxonomy_version_id` | `bigint` FK → `taxonomy_version` | ✓ | | Phiên bản taxonomy đã dùng |
| `extra_note` | `text` | ✓ | | Ghi chú riêng cho lần sinh này, ghép thêm vào ngữ cảnh (FR-3.5) |
| `provider_profile_id` | `bigint` FK → `provider_profile` | ✓ | | `NULL` khi hồ sơ đã bị xoá về sau |
| `api_credential_id` | `bigint` FK → `api_credential` | ✓ | | `NULL` khi bộ kết nối đã bị xoá về sau |
| `provider_snapshot` | `jsonb` | ✗ | `'{}'` | Chụp lại `{profile_name, kind, model, endpoint_host}` **tại thời điểm sinh**. Không chứa key, không chứa header |
| `model` | `text` | ✗ | | Tên model đã dùng, tách riêng để lọc và thống kê |
| `input_text` | `text` | ✓ | | Nội dung dán/trích được từ tài liệu (FR-8.5). **Dữ liệu nhạy cảm** — xem §6 |
| `input_chars` | `integer` | ✓ | | Số ký tự đầu vào, dùng để thống kê mà không phải đọc `input_text` |
| `is_summarized` | `boolean` | ✗ | `false` | Đầu vào đã bị cắt/tóm tắt vì vượt ngưỡng token (FR-4.9) |
| `original_caseset_json` | `jsonb` | ✓ | | **Bản gốc mô hình trả về, bất biến.** Không bao giờ `UPDATE` |
| `general_preconditions` | `jsonb` | ✗ | `'[]'` | Tiền điều kiện chung của cả bộ (FR-5.7) |
| `requested_groups` | `jsonb` | ✗ | tám nhóm | Nhóm A–H người dùng chọn ở màn sinh (FR-5.12). Lần sinh cũ điền sẵn cả tám nhóm |
| `skipped_groups` | `jsonb` | ✗ | `'[]'` | `[{group, reason}]` — nhóm bỏ qua kèm lý do (FR-5.4) |
| `error_messages` | `jsonb` | ✗ | `'[]'` | `[{field, message}]` — bảng tra thông báo lỗi (FR-5.8) |
| `token_in` | `integer` | ✓ | | |
| `token_out` | `integer` | ✓ | | |
| `cost_estimate` | `numeric(12,4)` | ✓ | | Chi phí ước tính nếu nhà cung cấp trả về (FR-2.10) |
| `duration_ms` | `integer` | ✓ | | Thời gian gọi mô hình |
| `attempt_count` | `smallint` | ✗ | `1` | Số lần gọi, gồm cả lần thử lại do JSON sai lược đồ (FR-5.3) |
| `error_class` | `text` | ✓ | | Lớp lỗi khi `status = 'failed'` |
| `error_message` | `text` | ✓ | | Thông báo lỗi gốc, **đã qua bộ che** (FR-10.12 giữ nguyên văn, NFR-S2 che bí mật) |
| `created_at` | `timestamptz` | ✗ | `now()` | |
| `started_at` | `timestamptz` | ✓ | | Lúc tác vụ nền bắt đầu chạy |
| `finished_at` | `timestamptz` | ✓ | | |
| `updated_at` | `timestamptz` | ✗ | `now()` | |

Bốn cột `original_caseset_json`, `general_preconditions`, `skipped_groups`, `error_messages` là chỗ
ở của những trường trong lược đồ `CaseSet` (SRS Phụ lục A) mà SRS §5 chưa cấp cột nào. Ba cột sau
lưu ở `generation` chứ không tách bảng vì chúng luôn được đọc-ghi trọn gói, không bao giờ truy vấn
lẻ từng phần tử.

**Vì sao giữ bản gốc ở một cột `jsonb` chứ không nhân đôi số dòng `generation_case`:** bản gốc chỉ
dùng để đối chiếu chất lượng mô hình (CODEBASE §9) — đọc nguyên khối, không sửa, không lọc, không
phân trang. Nhân đôi số dòng làm mọi truy vấn lưới phải kèm điều kiện lọc, và chỉ cần quên một lần
là lưới hiện lẫn cả hai bản.

**Vì sao vừa có `provider_profile_id` vừa có `provider_snapshot`:** khoá ngoại cho phép truy vết
ngược khi hồ sơ còn sống; ảnh chụp giữ ý nghĩa của bản ghi lịch sử khi hồ sơ đã bị xoá hoặc bị sửa
đổi. Chỉ giữ khoá ngoại thì lịch sử nói dối; chỉ giữ ảnh chụp thì mất liên kết.

### 3.9. `generation_case` — từng testcase (FR-6)

| Cột | Kiểu | Null | Mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `bigint` PK | ✗ | identity | |
| `generation_id` | `bigint` FK → `generation` U | ✗ | | |
| `seq` | `integer` U | ✗ | | Thứ tự hiển thị trên lưới; đổi được khi kéo thả (FR-6.5) |
| `case_code` | `text` U | ✗ | | `CHECK` khớp `^TC-[A-H][0-9]+$` (SRS Phụ lục A) |
| `group_code` | `text` | ✗ | | `CHECK IN ('A','B','C','D','E','F','G','H')` |
| `group_name` | `text` | ✗ | | Tên nhóm dạng chữ, ví dụ *Chặn phía server* |
| `title` | `text` | ✗ | | Mô tả ngắn của case |
| `precondition` | `text` | ✗ | | Tiền điều kiện riêng của case |
| `steps` | `jsonb` | ✗ | `'[]'` | **Mảng chuỗi**, mỗi phần tử một bước |
| `data` | `text` | ✓ | | Dữ liệu mẫu, mô tả theo đặc điểm chứ không phải id cụ thể (FR-5.6) |
| `expected` | `text` | ✗ | | Kết quả mong đợi |
| `case_type` | `text` | ✗ | | `normal` \| `abnormal` \| `boundary` |
| `priority` | `text` | ✗ | | `Cao` \| `Trung bình` \| `Thấp` |
| `is_edited` | `boolean` | ✗ | `false` | Người dùng đã sửa nội dung so với bản mô hình sinh |
| `is_user_added` | `boolean` | ✗ | `false` | Case do người dùng tự thêm, không có trong bản gốc |
| `created_at` | `timestamptz` | ✗ | `now()` | |
| `updated_at` | `timestamptz` | ✗ | `now()` | |

`steps` lưu `jsonb` chứ không phải một chuỗi nối bằng `\n`: bộ ghi Excel cần đánh số lại từng bước
(SRS Phụ lục D §E.3), và lưới sửa cần thêm/xoá từng bước. Nối chuỗi là ép mọi nơi phải tự tách lại,
mỗi nơi tách một kiểu.

Hai ràng buộc duy nhất `(generation_id, seq)` và `(generation_id, case_code)` phải khai
`DEFERRABLE INITIALLY DEFERRED`. Đổi thứ tự case là hoán vị `seq` trong một giao dịch — không hoãn
kiểm tra thì va chạm ngay ở lệnh `UPDATE` đầu tiên, và phải viết mã lách bằng giá trị tạm.

### 3.10. `uploaded_file` — file và ảnh đính kèm (FR-4, FR-8.7)

| Cột | Kiểu | Null | Mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `bigint` PK | ✗ | identity | |
| `generation_id` | `bigint` FK → `generation` | ✗ | | |
| `kind` | `text` | ✗ | | `document` \| `image` |
| `original_name` | `text` | ✗ | | Tên file người dùng tải lên |
| `stored_path` | `text` | ✗ | | Đường dẫn trong `UPLOAD_DIR`, **ngoài web root** (NFR-S6) |
| `mime` | `text` | ✗ | | Loại nhận diện theo **nội dung thật**, không theo phần mở rộng |
| `size_bytes` | `bigint` | ✗ | | `CHECK > 0` |
| `sha256` | `char(64)` | ✗ | | Băm nội dung; dùng để tham chiếu trong log thay cho tên file |
| `extracted_chars` | `integer` | ✓ | | Số ký tự trích được, `NULL` với ảnh |
| `expires_at` | `timestamptz` | ✗ | `now() + 30 days` | Hạn giữ file gốc (FR-8.7) |
| `purged_at` | `timestamptz` | ✓ | | Đã xoá file trên đĩa lúc nào. Bản ghi ở lại để lịch sử còn biết đã từng có file gì |
| `created_at` | `timestamptz` | ✗ | `now()` | |

Tách bảng thay vì để `input_files_json` trên `generation` vì hạn giữ file (FR-8.7) cần một cột để
đánh chỉ mục và một câu `DELETE` để dọn. Nhét trong JSON thì việc dọn thành quét toàn bảng và sửa
JSON từng dòng.

### 3.11. `generation_context` — bộ ngữ cảnh của một lần sinh (FR-3.3)

| Cột | Kiểu | Null | Mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `bigint` PK | ✗ | identity | |
| `generation_id` | `bigint` FK → `generation` U | ✗ | | |
| `context_preset_version_id` | `bigint` FK → `context_preset_version` U | ✗ | | Phiên bản đã dùng |
| `seq` | `integer` U | ✗ | | Thứ tự ghép vào prompt |

Bảng nối chứ không phải một cột mảng trên `generation`, vì cần hai thứ mà mảng không cho:
khoá ngoại `ON DELETE RESTRICT` để phiên bản đã dùng không bị xoá mất, và một chỗ để giữ
**thứ tự ghép** — đổi thứ tự là đổi prompt, nên nó là dữ liệu có ý nghĩa chứ không phải
chi tiết trình bày.

`generation.context_preset_version_id` vẫn còn, giữ bộ đầu tiên: dữ liệu tạo trước khi có
bảng này vẫn đọc được, và truy vấn "lần sinh dùng ngữ cảnh nào" thường chỉ cần bộ chính.


### 3.12. `generation_share` — chia sẻ chỉ đọc (FR-8.6)

| Cột | Kiểu | Null | Mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `bigint` PK | ✗ | identity | |
| `generation_id` | `bigint` FK → `generation` U | ✗ | | |
| `shared_with_user_id` | `bigint` FK → `user` U | ✗ | | Người được xem |
| `created_by` | `bigint` FK → `user` | ✓ | | Người chia sẻ |
| `created_at` | `timestamptz` | ✗ | `now()` | |

Chỉ đọc, không có cột quyền: có dòng nghĩa là xem được, không có dòng nghĩa là không. Cần quyền sửa
thì phải thêm cột, và phải sửa cả SRS trước.

### 3.13. `excel_template` — mẫu xuất file (FR-7)

| Cột | Kiểu | Null | Mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `bigint` PK | ✗ | identity | |
| `name` | `text` U | ✗ | | Tên mẫu hiển thị khi chọn (FR-7.10) |
| `file_path` | `text` | ✗ | | Mẫu mặc định trỏ vào `app/export/templates/`; mẫu công ty trỏ vào `TEMPLATE_DIR` |
| `sheet_name` | `text` | ✓ | | Trang chứa lưới case. `NULL` = trang đầu tiên |
| `header_row` | `integer` | ✓ | | Dòng tiêu đề đã dò được (FR-7.3). `NULL` = dò lại mỗi lần xuất |
| `column_alias_json` | `jsonb` | ✗ | `'{}'` | Bảng bí danh cột (FR-7.5), dạng `{"Điều kiện tiên quyết": "Tiền điều kiện"}` |
| `unmapped_columns_json` | `jsonb` | ✗ | `'[]'` | Cột trong mẫu chưa ánh xạ được, để màn quản trị nhắc bổ sung bí danh (FR-7.4) |
| `is_default` | `boolean` | ✗ | `false` | Đúng một bản `true` trong toàn hệ thống |
| `is_builtin` | `boolean` | ✗ | `false` | Mẫu mặc định cài sẵn: **không xoá, không sửa đè** (FR-7.11) |
| `uploaded_by` | `bigint` FK → `user` | ✓ | | |
| `created_at` | `timestamptz` | ✗ | `now()` | |
| `updated_at` | `timestamptz` | ✗ | `now()` | |

`is_builtin` được bảo vệ bằng trigger, không chỉ bằng mã ở tầng service:

```sql
CREATE FUNCTION protect_builtin_template() RETURNS trigger AS $$
BEGIN
  RAISE EXCEPTION 'Không xoá được mẫu Excel mặc định (FR-7.11)';
END $$ LANGUAGE plpgsql;

CREATE TRIGGER trg_excel_template_protect_builtin
  BEFORE DELETE ON excel_template
  FOR EACH ROW WHEN (OLD.is_builtin) EXECUTE FUNCTION protect_builtin_template();
```

### 3.14. `audit_log` — nhật ký thao tác (FR-9.4, CODEBASE §7.5)

| Cột | Kiểu | Null | Mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `bigint` PK | ✗ | identity | |
| `user_id` | `bigint` FK → `user` | ✓ | | `NULL` khi tài khoản đã bị xoá cứng |
| `username_snapshot` | `text` | ✗ | | Tên đăng nhập tại thời điểm ghi — nhật ký phải đọc được cả sau khi tài khoản biến mất |
| `action` | `text` | ✗ | | Tên cố định, ví dụ `credential.saved`, `auth.login_failed` |
| `target_type` | `text` | ✓ | | `generation` \| `provider_profile` \| `context_preset` \| … |
| `target_id` | `text` | ✓ | | Kiểu `text` để ghi được cả đối tượng không có id số |
| `result` | `text` | ✗ | | `success` \| `failure` |
| `ip` | `inet` | ✓ | | Địa chỉ nguồn |
| `request_id` | `uuid` | ✓ | | Nối với log ứng dụng (CODEBASE §7.4) |
| `detail` | `jsonb` | ✓ | | Chi tiết có cấu trúc. **Cấm** chứa API key và nội dung tài liệu người dùng |
| `created_at` | `timestamptz` | ✗ | `now()` | |

Bảng chỉ thêm, không sửa, không xoá lẻ — chỉ dọn theo hạn ở §7.

---

## 4. Ràng buộc và chỉ mục

| Bảng | Loại | Định nghĩa | Vì sao |
|---|---|---|---|
| `user` | duy nhất | `UNIQUE (lower(username))` | Không cho `Admin` và `admin` cùng tồn tại |
| `api_credential` | duy nhất | `UNIQUE (user_id, label)` | Tên hiển thị phải phân biệt được trong phạm vi một người |
| `api_credential` | duy nhất từng phần | `UNIQUE (user_id) WHERE is_default` | Mỗi người tối đa một bộ mặc định (FR-2.9) |
| `excel_template` | duy nhất từng phần | `UNIQUE ((true)) WHERE is_default` | Toàn hệ thống đúng một mẫu mặc định |
| `excel_template` | duy nhất từng phần | `UNIQUE ((true)) WHERE is_builtin` | Đúng một mẫu cài sẵn |
| `context_preset_version` | duy nhất | `UNIQUE (context_preset_id, version_no)` | Số phiên bản không trùng |
| `context_preset_version` | duy nhất từng phần | `UNIQUE (context_preset_id) WHERE is_current` | Mỗi bộ ngữ cảnh đúng một bản đang dùng |
| `taxonomy_version` | duy nhất từng phần | `UNIQUE ((true)) WHERE is_current` | Toàn hệ thống đúng một taxonomy đang dùng |
| `generation_case` | duy nhất hoãn | `UNIQUE (generation_id, seq) DEFERRABLE INITIALLY DEFERRED` | Cho phép hoán vị thứ tự trong một giao dịch |
| `generation_case` | duy nhất hoãn | `UNIQUE (generation_id, case_code) DEFERRABLE INITIALLY DEFERRED` | Đánh lại mã case theo nhóm mà không cần giá trị tạm |
| `generation_share` | duy nhất | `UNIQUE (generation_id, shared_with_user_id)` | Không chia sẻ trùng |
| `allowed_model_host` | duy nhất | `UNIQUE (pattern)` | |

Chỉ mục phục vụ truy vấn:

| Bảng | Chỉ mục | Đỡ cho |
|---|---|---|
| `generation` | `(user_id, created_at DESC)` | Danh sách lịch sử của chính mình (FR-8.2) |
| `generation` | `(status) WHERE status IN ('pending','running')` | Tác vụ nền quét việc đang chạy |
| `generation` | GIN `gin_trgm_ops` trên `screen_name`, `ticket` | Tìm kiếm chuỗi con — `LIKE '%…%'` trần quét toàn bảng |
| `generation_case` | `(generation_id, seq)` | Nạp lưới theo đúng thứ tự (đã có sẵn nhờ ràng buộc duy nhất) |
| `uploaded_file` | `(expires_at) WHERE purged_at IS NULL` | Việc dọn file hết hạn |
| `audit_log` | `(created_at DESC)`, `(user_id, created_at DESC)`, `(action, created_at DESC)` | Ba cách xem nhật ký trên màn quản trị |
| `api_credential` | `(user_id)` | Danh sách bộ kết nối của tôi |
| `provider_profile` | `(owner_user_id) WHERE owner_user_id IS NOT NULL` | Hồ sơ cá nhân; hồ sơ dùng chung ít nên quét tuần tự là đủ |

---

## 5. Chính sách xoá

| Quan hệ | `ON DELETE` | Hệ quả |
|---|---|---|
| `api_credential.user_id` → `user` | `CASCADE` | Xoá tài khoản là xoá key của họ. Đúng — key là tài sản riêng, không ai kế thừa |
| `api_credential.provider_profile_id` → `provider_profile` | `RESTRICT` | Không xoá được hồ sơ khi còn bộ kết nối trỏ vào. Buộc người dùng dọn trước, thay vì làm hỏng âm thầm |
| `provider_profile.owner_user_id` → `user` | `CASCADE` | Hồ sơ cá nhân chết theo chủ; hồ sơ dùng chung (`NULL`) không ảnh hưởng |
| `generation.user_id` → `user` | `RESTRICT` | **Không** cho xoá tài khoản còn lịch sử. Đường chính là khoá tài khoản (`is_active = false`) |
| `generation.provider_profile_id` → `provider_profile` | `SET NULL` | Xoá hồ sơ không làm hỏng lịch sử; ý nghĩa còn lại ở `provider_snapshot` |
| `generation.api_credential_id` → `api_credential` | `SET NULL` | Như trên |
| `generation.context_preset_version_id` → `context_preset_version` | `RESTRICT` | Phiên bản đã dùng để sinh thì không được xoá — mất nó là mất khả năng đối chứng |
| `generation.taxonomy_version_id` → `taxonomy_version` | `RESTRICT` | Như trên |
| `generation_case.generation_id` → `generation` | `CASCADE` | Case không có ý nghĩa ngoài lần sinh của nó |
| `uploaded_file.generation_id` → `generation` | `CASCADE` | Xoá lần sinh thì xoá bản ghi file; **file trên đĩa do service xoá**, CSDL không với tới được |
| `generation_share.*` | `CASCADE` | Chia sẻ chết theo cả hai đầu |
| `context_preset_version.context_preset_id` → `context_preset` | `RESTRICT` | Xoá bộ ngữ cảnh phải xoá phiên bản trước, mà phiên bản lại bị `RESTRICT` từ `generation` — nghĩa là bộ ngữ cảnh **đã dùng** thì chỉ ẩn được (`is_active = false`), không xoá được |
| `audit_log.user_id` → `user` | `SET NULL` | Nhật ký sống lâu hơn tài khoản; danh tính giữ ở `username_snapshot` |
| `excel_template.uploaded_by` → `user` | `SET NULL` | |
| `allowed_model_host.created_by` → `user` | `SET NULL` | |

**Xoá một lần sinh** (FR-8.4) là xoá cứng dòng `generation`: kéo theo case, file, chia sẻ. Đây là
thao tác người dùng chủ động, có ghi nhật ký, và không ảnh hưởng ai khác.

**Xoá một tài khoản** (FR-1.6) trên thực tế chỉ chạy được với tài khoản chưa từng sinh lần nào. Giao
diện phải nói thẳng điều đó và mời khoá tài khoản thay vì xoá.

---

## 6. Dữ liệu nhạy cảm

| Cột | Mức | Cách bảo vệ | Cấm tuyệt đối |
|---|---|---|---|
| `api_credential.api_key_encrypted` | **Cao nhất** | Mã hoá Fernet, khoá ở `ENCRYPTION_KEY` (NFR-S1) | Ghi log, trả về client dạng rõ, xuất ra bản sao lưu dạng rõ |
| `provider_profile.headers_json` phần tử có `is_secret` | Cao | Che khi hiển thị và khi ghi log (NFR-S10) | Ghi log nguyên văn |
| `user.password_hash` | Cao | bcrypt cost ≥ 12 | Trả về bất kỳ API nào |
| `generation.input_text` | **Trung bình — dễ bị xem nhẹ** | Chỉ chủ sở hữu và người được chia sẻ đọc được | Ghi vào log ứng dụng (CODEBASE §7.2), ghi vào `audit_log.detail` |
| `generation.original_caseset_json`, `generation_case.*` | Trung bình | Như trên | Ghi vào log ứng dụng |
| `uploaded_file.stored_path` | Thấp | File nằm ngoài web root | Phơi đường dẫn ra URL tải file |

`generation.input_text` là chỗ dễ mất cảnh giác nhất: nó là **tài liệu nghiệp vụ nội bộ của khách
hàng** (RR-07), nhưng vì nằm trong CSDL nên hay bị coi như dữ liệu ứng dụng bình thường. Bản sao lưu
`pg_dump` chứa nó ở dạng rõ — bản sao lưu phải được đối xử như tài liệu mật, không để trên ổ đĩa
dùng chung.

`api_key_hint` cố ý chỉ giữ 4 ký tự cuối. Không lưu thêm độ dài, không lưu tiền tố đầy đủ: gộp lại
đủ nhiều mảnh thì thành manh mối dò key.

---

## 7. Vòng đời dữ liệu

| Dữ liệu | Hạn | Cơ chế | Lệnh |
|---|---|---|---|
| File và ảnh tải lên | 30 ngày (FR-8.7) | Xoá file trên đĩa, giữ bản ghi và đặt `purged_at` | `python -m app.cli purge-uploads` |
| `audit_log` | `AUDIT_RETENTION_DAYS`, mặc định 365 | Xoá cứng dòng quá hạn | `python -m app.cli purge-audit` |
| `generation` và case | **Không tự xoá** | Chỉ xoá khi người dùng chủ động (FR-8.4) | — |
| `context_preset_version`, `taxonomy_version` | **Không bao giờ xoá** | Bị `RESTRICT` giữ lại | — |
| Lần sinh treo ở `running` quá 30 phút | Đánh dấu `failed` | Tránh bản ghi kẹt vĩnh viễn khi container bị giết giữa chừng | `python -m app.cli reap-stale-generations` |

Ba lệnh trên chạy bằng cron trên máy chủ, cùng chỗ với việc sao lưu (ARCHITECTURE §11). Chúng phải
**chạy lại được nhiều lần mà không hỏng** — nếu không, một lần chạy trùng là một sự cố.

---

## 8. Dữ liệu hạt giống

| Dữ liệu | Nạp bằng | Vì sao |
|---|---|---|
| Bộ ngữ cảnh VLXP (SRS Phụ lục C) | Migration Alembic, gắn `is_seeded = true` | Có sẵn ngay sau khi cài, không đợi ai bấm nút (FR-3.2) |
| Taxonomy A–H (SRS Phụ lục B) | Migration Alembic, `version_no = 1`, `is_current = true` | Không có nó thì không sinh được case nào |
| Mẫu Excel mặc định | Migration Alembic, `is_builtin = true`, `is_default = true`, `file_path` trỏ vào `app/export/templates/` | SRS Phụ lục D |
| Sáu hồ sơ mô hình gắn sẵn (Anthropic, OpenAI, Gemini, OpenCode Zen, OpenCode Go, OpenCode Zen (Claude)) | Migration Alembic, `kind = 'builtin'`, `is_seeded = true` | Người dùng chỉ cần nhập key |
| `allowed_model_host` | Từ `ALLOWED_MODEL_HOSTS` lúc chạy migration lần đầu | Giữ tương thích với cấu hình đã có, sau đó quản trị sửa trên UI-10 |
| Tài khoản quản trị đầu tiên | `python -m app.cli create-admin` | **Không** nạp bằng migration: mật khẩu mặc định trong migration là một lỗ hổng đi theo mọi bản cài (FR-1.7) |

Hạt giống nạp bằng migration phải **kiểm tra tồn tại trước khi chèn** — chạy lại `alembic upgrade
head` trên CSDL đã có dữ liệu không được sinh bản trùng.

---

## 9. Quy ước migration

- Một thay đổi nghiệp vụ = một revision. Không gộp nhiều việc không liên quan vào một file.
- Tên revision viết bằng động từ: `add_uploaded_file_table`, `add_is_builtin_to_excel_template`.
- **Đọc lại file `--autogenerate` sinh ra trước khi chạy** — nó hay bỏ sót đổi tên cột và ràng buộc
  `CHECK` (CODEBASE §9).
- Mọi revision phải **tương thích ngược một bậc** (ARCHITECTURE §9). Cụ thể ở mức cột:

| Việc | Cách làm đúng |
|---|---|
| Thêm cột | Cho phép `NULL` hoặc có `DEFAULT`. Đặt `NOT NULL` ở lần phát hành sau, khi đã lấp đầy dữ liệu cũ |
| Thêm giá trị vào tập `CHECK` | Nới `CHECK` trước một bản, mã sinh giá trị mới ở bản sau |
| Xoá cột | Bản A: mã ngừng đọc. Bản B: `DROP COLUMN` |
| Đổi tên cột | Không đổi tên. Thêm cột mới → chép → bỏ cột cũ ở bản sau |
| Thêm chỉ mục trên bảng lớn | `CREATE INDEX CONCURRENTLY`, đặt trong revision riêng không có giao dịch |

- Revision làm mất dữ liệu (`DROP COLUMN`, `DROP TABLE`) phải ghi rõ trong mô tả thẻ phát hành và
  **sao lưu thủ công trước khi chạy**.

---

## 10. Năm truy vấn nóng

| # | Truy vấn | Chạy khi | Chỉ mục đỡ |
|---|---|---|---|
| 1 | Lịch sử của tôi, mới nhất trước, phân trang | Mở UI-04 | `generation (user_id, created_at DESC)` |
| 2 | Tìm lịch sử theo tên màn hình hoặc ticket | Gõ vào ô tìm kiếm | GIN `gin_trgm_ops` |
| 3 | Nạp toàn bộ case của một lần sinh theo `seq` | Mở lưới UI-03 | `generation_case (generation_id, seq)` |
| 4 | Đếm case theo nhóm để cảnh báo nhóm E/F/G rỗng | Mỗi lần vẽ lại lưới (FR-6.9) | Không cần chỉ mục riêng — luôn nằm trong phạm vi một `generation_id` |
| 5 | Nhật ký thao tác 30 ngày gần nhất | Mở màn quản trị | `audit_log (created_at DESC)` |

Truy vấn 4 tính từ dữ liệu đã nạp cho truy vấn 3, không gọi lại CSDL. Ở quy mô vài trăm case một
lần sinh, đếm trong bộ nhớ nhanh hơn một vòng đi-về CSDL.

---

## 11. Sao lưu và khôi phục ở mức dữ liệu

Thứ tự khôi phục, làm sai thứ tự là hỏng:

1. `ENCRYPTION_KEY` — **trước tiên**. Không có nó thì cột `api_key_encrypted` khôi phục về cũng vô
   dụng vĩnh viễn (ARCHITECTURE §11).
2. `pg_restore` toàn bộ CSDL.
3. `rsync` lại `UPLOAD_DIR` và `TEMPLATE_DIR`.
4. Chạy `alembic upgrade head` — bản sao lưu có thể cũ hơn mã đang chạy.
5. Chạy `python -m app.cli reap-stale-generations` — mọi lần sinh đang `running` lúc sự cố đều đã
   chết cùng tiến trình cũ.

Nếu mất `ENCRYPTION_KEY`: dữ liệu **không** mất, nhưng mọi API key thành rác. Cách xử lý là
`UPDATE api_credential SET api_key_encrypted = NULL, api_key_hint = NULL` rồi báo toàn bộ người dùng
nhập lại key — không phải thảm hoạ dữ liệu, nhưng là sự cố mất niềm tin và hoàn toàn tránh được.

---

## 12. Truy vết yêu cầu → bảng

| Yêu cầu (SRS) | Bảng |
|---|---|
| FR-1 Xác thực và tài khoản | `user` |
| FR-2 Nhà cung cấp và API key | `api_credential`, `provider_profile` (gồm `models_json`) |
| FR-3 Bộ ngữ cảnh, Taxonomy | `context_preset`, `context_preset_version`, `taxonomy_version`, `generation_context` |
| FR-4 Nạp tài liệu | `uploaded_file`, `generation.input_text` |
| FR-5 Sinh testcase | `generation`, `generation_case` |
| FR-6 Lưới sửa | `generation_case` (`is_edited`, `is_user_added`, `seq`) |
| FR-7 Xuất Excel | `excel_template` |
| FR-8 Lịch sử | `generation`, `generation_share`, `uploaded_file.expires_at` |
| FR-9 Quản trị | `user`, `audit_log`, `excel_template`, `allowed_model_host` |
| FR-10 Mô hình tuỳ chỉnh | `provider_profile`, `allowed_model_host` |
| NFR-S1, S2 | `api_credential.api_key_encrypted`, `api_key_hint` |
| NFR-S9 | `allowed_model_host` |

---

## 13. Bảy điểm đã đưa ngược vào SRS

Bảy điểm dưới đây phát sinh khi thiết kế CSDL, vì SRS §5 (bản 1.2) chưa cấp chỗ chứa cho chúng.
**Đã bổ sung vào SRS v1.3** — ghi lại ở đây để giữ lý do, không phải việc còn tồn.

| # | Nội dung | Vì sao cần | Nơi đã ghi ở SRS |
|---|---|---|---|
| 1 | Bảng `context_preset_version`, `taxonomy_version` | Một cột `version` bị ghi đè thì không truy vết được gì | FR-3.4, FR-3.8, §5 |
| 2 | Bảng `allowed_model_host` | UI-10 hứa có màn quản trị nhưng allowlist lại ở biến môi trường — hai nguồn sự thật | FR-9.6, FR-10.10, NFR-O2 |
| 3 | Bảng `uploaded_file` | Hạn giữ 30 ngày không có chỗ bám nếu file nằm trong một cột JSON | FR-8.7, §5 |
| 4 | Bảng `generation_share` | FR-8.6 có trong SRS nhưng không có bảng | FR-8.6, §5 |
| 5 | Bốn cột `original_caseset_json`, `general_preconditions`, `skipped_groups`, `error_messages` | Lược đồ `CaseSet` (Phụ lục A) có bốn phần này mà §5 không cấp cột nào | §5 |
| 6 | Taxonomy nằm ở CSDL, không phải file `prompt/taxonomy.md` | NFR-M3 nói sửa bộ luật không cần triển khai lại | FR-3.7, NFR-M3 |
| 7 | `must_change_password`, `failed_login_count`, `locked_until` trên `user` | Mật khẩu tạm do quản trị đặt sẽ sống mãi nếu không có gì buộc đổi | FR-1.9, FR-1.10 |

Điểm 6 kéo theo một thay đổi ở CODEBASE: `prompt/taxonomy.md` trong repo trở thành **giá trị hạt
giống**, còn `prompt/builder.py` phải đọc taxonomy đang dùng từ CSDL.

---

## Phụ lục — Lịch sử sửa đổi

| Phiên bản | Ngày | Nội dung | Người sửa |
|---|---|---|---|
| 1.0 | 2026-08-24 | Bản đầu: 13 bảng, ràng buộc, chỉ mục, chính sách xoá, vòng đời dữ liệu; đi kèm SRS v1.2 | |
| 1.2 | 2026-08-25 | 14 bảng. Thêm `generation_context` (chọn nhiều bộ ngữ cảnh) và cột `provider_profile.models_json` (nguồn cho ô chọn model) | |
| 1.1 | 2026-08-24 | §13 chuyển từ *việc còn tồn* sang *đã đưa vào SRS v1.3*; cập nhật tham chiếu tài liệu đi kèm | |
