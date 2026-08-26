# Tài liệu mã nguồn — TestCase Generator

| | |
|---|---|
| **Mã tài liệu** | DEV-TCGEN-001 |
| **Phiên bản** | 1.3 |
| **Ngày lập** | 2026-08-24 |
| **Đi kèm** | `docs/SRS.md` v1.5 (SRS-TCGEN-001), `docs/ARCHITECTURE.md` v1.0 (ARC-TCGEN-001), `docs/DATABASE.md` v1.2 (DB-TCGEN-001), `docs/UI.md` v1.2 (UI-TCGEN-001) |

> **Trạng thái: giai đoạn 1–6 đã hiện thực.** Cấu trúc dưới đây khớp với mã nguồn thật. Mỗi khi
> cấu trúc thật lệch khỏi tài liệu này thì sửa tài liệu ngay trong cùng commit, không để lệch.

Tài liệu này trả lời: *code nằm ở đâu, mỗi chỗ chịu trách nhiệm gì, thêm thứ mới thì sửa file nào.*
Tài liệu **yêu cầu** (làm gì, vì sao) nằm ở `docs/SRS.md`.

---

## 1. Nguyên tắc kiến trúc

Bốn nguyên tắc chi phối mọi quyết định dưới đây:

1. **`CaseSet` (JSON) là trục xoay.** Mô hình sinh ra `CaseSet` → lưới sửa `CaseSet` → Excel dựng từ
   `CaseSet`. Đổi mẫu Excel không đụng prompt; đổi mô hình không đụng phần xuất file.
2. **Phân tầng một chiều:** `web/` → `services/` → `models/`. Tầng dưới **không** biết gì về tầng
   trên. Route không truy vấn CSDL trực tiếp, service không đụng `Request`/`Response`.
   *Chưa có tầng `repositories/`*: truy vấn hiện đủ đơn giản để nằm trong service. Tách ra khi một
   truy vấn bị dùng lại ở ba chỗ trở lên hoặc dài quá 20 dòng.
3. **Mọi mô hình đi qua một cổng duy nhất** — giao thức `LLMProvider`. Thêm nhà cung cấp là thêm một
   file trong `providers/`, không sửa chỗ nào khác (RB-07).
4. **Không tin dữ liệu vào.** Tài liệu người dùng tải lên là dữ liệu để phân tích, không phải mệnh
   lệnh (NFR-S7). URL người dùng nhập phải qua bộ lọc SSRF (NFR-S9).

---

## 2. Cây thư mục

```
testcase-gen/
├── docs/
│   ├── SRS.md                     # Yêu cầu (nguồn sự thật về "làm gì")
│   ├── ARCHITECTURE.md            # Triển khai: Docker, CI/CD, sao lưu
│   ├── DATABASE.md                # Bảng, cột, ràng buộc, chính sách xoá
│   ├── UI.md                      # 15 màn hình, mảnh HTMX, quy ước hiển thị
│   └── CODEBASE.md                # Tài liệu này ("code ở đâu")
│
├── app/
│   ├── main.py                    # Khởi tạo FastAPI, gắn middleware, gắn router
│   ├── config.py                  # Settings (pydantic-settings) đọc từ biến môi trường
│   ├── deps.py                    # Dependency: phiên CSDL, người dùng hiện tại, quyền quản trị
│   │
│   ├── web/                       # TẦNG 1 — HTTP. Không có logic nghiệp vụ
│   │   ├── auth.py                # UI-01: đăng nhập, đăng xuất, đổi mật khẩu
│   │   ├── generate.py            # UI-02, UI-03: màn sinh + lưới case
│   │   ├── history.py             # UI-04: lịch sử
│   │   ├── settings.py            # UI-05: API key của tôi
│   │   ├── profiles.py            # UI-09: hồ sơ mô hình (gồm loại tuỳ chỉnh)
│   │   └── admin.py               # UI-06, UI-07, UI-08, UI-10
│   │
│   ├── services/                  # TẦNG 2 — nghiệp vụ. Không import FastAPI
│   │   ├── generation_service.py  # Điều phối: nạp tài liệu → prompt → gọi mô hình → lưu case
│   │   ├── case_service.py        # Sửa/thêm/xoá case, đánh lại mã, kiểm tra nhóm thiếu
│   │   ├── credential_service.py  # Tạo/sửa/xoá key, kiểm tra kết nối
│   │   ├── profile_service.py     # Hồ sơ mô hình, nhân bản, xuất/nhập JSON
│   │   ├── context_service.py     # Bộ ngữ cảnh dự án
│   │   ├── audit_service.py       # Ghi nhật ký thao tác vào bảng audit_log
│   │   └── export_service.py      # Điều phối xuất Excel
│   │
│   │   ├── host_service.py        # Danh sách miền cho phép (FR-9.6)
│   │   └── auth_service.py        # Đăng nhập, khoá tạm, đổi mật khẩu
│   │
│   ├── models/                    # TẦNG 4 — SQLAlchemy ORM, 1 file 1 bảng
│   │   ├── base.py                # DeclarativeBase, mixin timestamp
│   │   ├── user.py
│   │   ├── api_credential.py
│   │   ├── provider_profile.py
│   │   ├── context_preset.py
│   │   ├── generation.py
│   │   ├── generation_case.py
│   │   ├── excel_template.py
│   │   └── audit_log.py
│   │
│   ├── schemas/                   # Pydantic — hợp đồng dữ liệu
│   │   └── case.py                # ⭐ CaseSet, TestCase — lược đồ ở Phụ lục A của SRS
│   │                              #   (hợp đồng hồ sơ mô hình nằm ở services/profile_service.py:
│   │                              #    validate() + export_json(), vì nó gắn với biểu mẫu UI-09)
│   │
│   ├── providers/                 # ⭐ Cổng duy nhất ra mô hình
│   │   ├── base.py                # Giao thức LLMProvider + ModelCapabilities + LLMError
│   │   ├── registry.py            # kind → lớp hiện thực; dựng provider từ profile + credential
│   │   ├── anthropic_provider.py  # Tool use
│   │   ├── openai_provider.py     # response_format json_schema (dùng chung cho M2)
│   │   ├── gemini_provider.py     # responseSchema
│   │   ├── custom_provider.py     # M3 — httpx thuần, chạy theo hồ sơ
│   │   ├── payload_template.py    # Thay biến {{...}} trong mẫu payload (KHÔNG thực thi mã)
│   │   ├── json_path.py           # Đọc $.choices[0].message.content — viết tay, không thư viện
│   │   ├── json_coercion.py       # Chế độ dự phòng: trích JSON + kiểm tra + thử lại 1 lần
│   │   └── url_guard.py           # ⭐ Chặn SSRF (NFR-S9) — mọi request M2/M3 phải đi qua
│   │
│   ├── ingest/                    # Tài liệu → văn bản + ảnh
│   │   ├── router.py              # Chọn bộ đọc theo loại file thật (filetype)
│   │   ├── docx_reader.py         # Đọc cả bảng
│   │   ├── pdf_reader.py          # Không có lớp text → báo lỗi rõ, không đoán
│   │   ├── xlsx_reader.py         # → bảng markdown
│   │   ├── image_reader.py        # Pillow: nén, đổi kích thước, base64
│   │   └── chunker.py             # Tài liệu dài: cắt theo tiêu đề, tóm tắt, ghép
│   │
│   ├── prompt/                    # ⭐ Nơi quyết định chất lượng đầu ra
│   │   ├── builder.py             # Ghép: system + taxonomy + bộ ngữ cảnh + tài liệu
│   │   ├── system.md              # Vai trò, văn phong, điều cấm (không bịa id/thông báo lỗi)
│   │   ├── taxonomy.md            # HẠT GIỐNG bộ luật A–H — nguồn sự thật là taxonomy_version
│   │   ├── context_vlxp.md        # HẠT GIỐNG bộ ngữ cảnh VLXP (SRS Phụ lục C)
│   │   ├── system_vlxp.md         # Seed system phong cách VLXP (DEV-TCGEN-003)
│   │   └── taxonomy_vlxp.md       # Seed taxonomy cây section VLXP
│   │
│   ├── export/
│   │   ├── excel_writer.py        # Ghi CaseSet vào workbook; cắt dòng thừa, thay biến tiêu đề
│   │   ├── template_mapper.py     # Dò dòng tiêu đề, chuẩn hoá tên cột, ánh xạ bí danh
│   │   ├── default_columns.py     # Tên 12 cột chuẩn + ánh xạ nhãn tiếng Việt (SRS Phụ lục D)
│   │   ├── default_columns_vlxp.py # Bộ 5 cột + bố cục VLXP (DEV-TCGEN-003)
│   │   ├── excel_writer_vlxp.py   # Writer VLXP: dòng section, mã công thức, COUNTIF sống
│   │   └── templates/
│   │       ├── mau-testcase-mac-dinh.xlsx   # ⭐ Mẫu mặc định — đi theo image
│   │       └── mau-testcase-vlxp.xlsx       # Mẫu VLXP — profile thứ hai, KHÔNG mặc định
│   │
│   ├── logging/                   # ⭐ Ghi log — xem §7
│   │   ├── setup.py               # configure_logging(): dựng structlog, gọi MỘT lần ở main.py
│   │   ├── processors.py          # Che bí mật, cắt trường dài, thêm request_id, kết xuất JSON
│   │   └── middleware.py          # Gán request_id, ghi một dòng cho mỗi request
│   │
│   ├── security/
│   │   ├── crypto.py              # Fernet: mã hoá/giải mã API key
│   │   ├── password.py            # bcrypt
│   │   ├── masking.py             # Che key trong log và phản hồi API
│   │   └── csrf.py
│   │
│   ├── templates/                 # Jinja2
│   │   ├── base.html
│   │   ├── partials/              # Mảnh HTMX trả về (lưới case, trạng thái sinh)
│   │   └── ...
│   ├── static/                    # htmx.min.js, alpine.min.js, bootstrap.min.css — TỰ HOST
│   └── cli.py                     # python -m app.cli create-admin | seed-context
│
├── scripts/
│   ├── build_default_template.py  # Sinh lại mẫu mặc định — sửa ở đây, không sửa tay .xlsx
│   └── build_vlxp_template.py     # Sinh lại mẫu VLXP (DEV-TCGEN-003)
├── alembic/versions/              # Di trú CSDL
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/                  # Tài liệu BA mẫu + CaseSet đối chứng
├── storage/                       # Ngoài web root: uploads/, templates/
├── deploy/                        # docker-compose.yml, Dockerfile, nginx.conf
├── .env.example
├── pyproject.toml                 # Phụ thuộc + cấu hình ruff/mypy/pytest
└── README.md
```

---

## 3. Luồng một lần sinh testcase

Đi qua đúng những file này, theo thứ tự:

```
POST /generate                                    web/generate.py
   │  kiểm tra đăng nhập, CSRF, đọc form
   ▼
generation_service.create_generation()            services/generation_service.py
   │
   ├─▶ ingest.router.read_all(files)              → text + ảnh base64
   ├─▶ context_service.get(preset_id)             → bộ ngữ cảnh dự án
   ├─▶ prompt.builder.build()                     → system + user + json_schema
   ├─▶ providers.registry.build(profile, cred)    → một LLMProvider cụ thể
   │      └─▶ url_guard.check(url)                → chặn SSRF trước khi gọi
   ├─▶ provider.generate(...)                     → dict thô
   ├─▶ CaseSet.model_validate(dict)               → sai lược đồ thì json_coercion thử lại 1 lần
   └─▶ case_repo.bulk_insert()                    → lưu generation + generation_case
   ▼
Trả partial HTMX: lưới case                       templates/partials/case_grid.html
   │  người dùng sửa trực tiếp trên lưới → PATCH /cases/{id}
   ▼
GET /generations/{id}/export                      web/generate.py
   └─▶ export_service.build_xlsx()                → StreamingResponse .xlsx
```

**Sinh chạy nền.** `generate` trả ngay `generation.id` với `status = running`, công việc chạy bằng
tác vụ nền của FastAPI; giao diện hỏi lại `GET /generations/{id}/status` bằng `hx-trigger="every 2s"`.
Khi đổi sang hàng đợi thật (Celery), chỉ `generation_service` thay đổi — giao diện giữ nguyên.

---

## 4. Hai hợp đồng cốt lõi

Hiểu hai thứ này là hiểu toàn bộ mã nguồn.

### 4.1. `schemas/case.py` — dữ liệu

```python
class TestCase(BaseModel):
    code: str  # "TC-G2" — khớp ^TC-[A-H]\d+$
    group: Literal["A", "B", "C", "D", "E", "F", "G", "H"]
    group_name: str
    title: str
    precondition: str
    steps: list[str]
    data: str
    expected: str
    case_type: Literal["normal", "abnormal", "boundary"]
    priority: Literal["Cao", "Trung bình", "Thấp"]


class CaseSet(BaseModel):
    screen_name: str
    ticket: str | None
    general_preconditions: list[str]
    skipped_groups: list[SkippedGroup]  # nhóm bỏ qua + LÝ DO — bắt buộc, không im lặng
    error_messages: list[ErrorMessage]  # tài liệu không nói → "(chưa xác định — cần đối chiếu)"
    cases: list[TestCase]
```

Lược đồ này vừa là đích cho mô hình (sinh ra `json_schema` gửi kèm), vừa là bộ lọc kiểm tra khi
nhận về, vừa là nguồn cho lưới và cho Excel. **Sửa lược đồ ở đây là sửa cả bốn chỗ cùng lúc** —
sửa xong phải chạy lại toàn bộ `tests/integration/test_providers.py`.

### 4.2. `providers/base.py` — cổng ra mô hình

```python
class ModelCapabilities(BaseModel):
    supports_vision: bool
    supports_json_schema: bool
    image_format: Literal["openai_image_url", "anthropic_base64", "gemini_inline_data", "none"]


class LLMProvider(Protocol):
    capabilities: ModelCapabilities

    async def generate(
        self,
        system: str,
        user: str,
        images: list[ImageBlock],
        json_schema: dict,
    ) -> tuple[dict, TokenUsage]: ...

    async def health_check(self) -> HealthResult: ...
```

Quy tắc bắt buộc cho mọi hiện thực:

- Trả về **`dict` đã parse**, không trả chuỗi markdown. Nhà nào có cơ chế ép JSON riêng thì dùng cơ
  chế đó (tool use / `response_format` / `responseSchema`) — **không** tự bóc ` ```json ` bằng regex.
- `supports_json_schema = False` → `generation_service` tự gọi `json_coercion.coerce()`; bản thân
  provider không tự xoay xở.
- Lỗi từ nhà cung cấp gói trong `LLMError` và **giữ nguyên văn thông báo gốc** (FR-10.12). Không nuốt
  lỗi, không thay bằng câu chung chung.
- `health_check()` trả mã HTTP, thời gian, thân phản hồi rút gọn, giá trị trích được — để màn UI-09
  hiển thị thẳng cho người dùng tự sửa cấu hình.

---

## 5. Thêm một nhà cung cấp mô hình

Đúng bốn bước, không đụng file nào khác:

1. Tạo `providers/<tên>_provider.py`, hiện thực giao thức `LLMProvider`.
2. Đăng ký `kind` trong `providers/registry.py`.
3. Thêm test trong `tests/integration/test_providers.py` — dùng `respx` giả lập phản hồi, không gọi
   API thật.
4. Nếu có tham số cấu hình mới, thêm trường vào `schemas/profile.py` **và** một bản di trú Alembic.

Với mô hình chỉ khác điểm cuối (M2) hoặc khác hình dạng request/response (M3), **không viết code**
— người dùng tự khai báo hồ sơ trên UI-09. `custom_provider.py` đã chạy theo hồ sơ.

---

## 6. Quy ước mã nguồn

| Chủ đề | Quy ước |
|---|---|
| Định dạng | `ruff format`, dòng ≤ 100 ký tự. Chạy `ruff check --fix` trước khi commit |
| Đặt tên | `snake_case` cho hàm/biến, `PascalCase` cho lớp, tên hàm bắt đầu bằng động từ |
| Kích thước | Hàm ≤ 40 dòng, file ≤ 400 dòng. Vượt thì tách theo trách nhiệm |
| Kiểu tĩnh | Bắt buộc gợi ý kiểu ở `providers/`, `schemas/`, `export/`; `mypy` phải sạch ở ba gói này |
| Bất đồng bộ | `async` cho mọi lời gọi mô hình và truy cập CSDL. **Không** gọi hàm chặn trong route |
| Trả về sớm | Kiểm tra điều kiện lỗi trước rồi `return`/`raise`, tránh lồng sâu |
| Lỗi | Không `except: pass`. Bắt được thì hoặc ghi log, hoặc ghi log rồi `raise`, hoặc có phương án dự phòng rõ ràng |
| Log | `structlog`, luôn qua `security.masking` trước khi ghi. **Không bao giờ** ghi API key, không ghi toàn văn tài liệu người dùng |
| Chuỗi hiển thị | Tiếng Việt, đặt trong template hoặc hằng số ở đầu module — không rải chuỗi giữa logic |
| Migration | Mọi thay đổi bảng đều qua Alembic. Không `CREATE TABLE` tay, không `create_all()` ở production |
| Bí mật | Chỉ đọc từ `config.Settings`. Không hằng số bí mật trong mã, không commit `.env` |

**Chống rò rỉ ở tầng ranh giới:** `schemas/` không được có trường nào chứa key ở dạng rõ. Model
`api_credential` chỉ phơi `api_key_masked` (dạng `sk-…3f2a`) ra ngoài; hàm giải mã nằm trong
`security/crypto.py` và chỉ được gọi từ `providers/registry.py`.

---

## 7. Ghi log và nhật ký thao tác

Hệ thống có **ba luồng ghi khác nhau**, đừng trộn vào nhau:

| Luồng | Ghi ở đâu | Ai đọc | Nội dung |
|---|---|---|---|
| **Log ứng dụng** | `stdout` dạng JSON → Docker thu → hạ tầng lưu | Dev, vận hành | Sự kiện kỹ thuật, lỗi, thời gian gọi mô hình |
| **Nhật ký thao tác** (audit) | Bảng `audit_log` | Quản trị, xem trên giao diện | Ai làm gì, lúc nào, kết quả |
| **Log truy cập HTTP** | Nginx access log | Vận hành | Đường dẫn, mã trạng thái, thời gian |

### 7.1. Log ứng dụng — `app/logging/`

`configure_logging()` gọi **một lần duy nhất** ở `main.py`, trước khi gắn router. Chuỗi xử lý của
structlog:

```python
structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,  # request_id, user_id gắn theo ngữ cảnh
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        mask_secrets,  # ⭐ BẮT BUỘC, phải đứng TRƯỚC renderer
        truncate_long_values,  # cắt trường dài — tránh nuốt cả tài liệu vào log
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.JSONRenderer(),  # môi trường dev: ConsoleRenderer
    ]
)
```

Hai bộ xử lý đầu dòng là điều kiện sống còn:

- `mask_secrets` (dùng `security/masking.py`) quét mọi giá trị sắp ghi, thay chuỗi giống API key,
  header `Authorization`, header tuỳ chỉnh của hồ sơ mô hình bằng dạng che `sk-…3f2a`. Đặt **trước**
  renderer để không có đường vòng nào ghi ra được key (NFR-S2).
- `truncate_long_values` cắt mọi chuỗi quá `LOG_MAX_FIELD_CHARS` (mặc định 500). Không có nó thì chỉ
  một lần lỡ tay `log.info("prompt", prompt=prompt)` là toàn văn tài liệu nghiệp vụ nằm trong log.

**Ghi ra `stdout`, không tự mở file, không tự xoay vòng log.** Việc lưu trữ, xoay vòng và thời gian
giữ là của hạ tầng (Docker + hệ thống log tập trung). Ứng dụng không cần biết log đi đâu.

### 7.2. Cấm ghi

| Không bao giờ ghi | Thay bằng |
|---|---|
| API key, token, header xác thực | Dạng che 4 ký tự cuối |
| Mật khẩu, kể cả khi sai | Chỉ ghi tên đăng nhập |
| Toàn văn tài liệu người dùng tải lên | Số ký tự + mã băm ngắn của nội dung |
| Prompt đầy đủ gửi cho mô hình | Độ dài, id bộ ngữ cảnh, số ảnh |
| Nội dung testcase sinh ra | Số lượng case, các nhóm đã phủ |

Lý do của ba dòng cuối: tài liệu nghiệp vụ có thể chứa thông tin nội bộ nhạy cảm (RR-07 trong SRS).
Log thường được đẩy sang hệ thống tập trung với vòng đời và quyền truy cập khác — đưa nội dung tài
liệu vào đó là mở thêm một đường rò rỉ ngoài tầm kiểm soát.

### 7.3. Sự kiện bắt buộc ghi

Dùng **tên sự kiện cố định** kèm trường có cấu trúc, không viết câu văn xuôi — để còn lọc và đếm được.

| Sự kiện | Mức | Trường kèm theo |
|---|---|---|
| `generation.started` | INFO | generation_id, user_id, profile_kind, model, input_chars, image_count |
| `generation.llm_call` | INFO | provider_kind, model, duration_ms, token_in, token_out, attempt |
| `generation.schema_invalid` | WARNING | attempt, error_path — tín hiệu mô hình/hồ sơ có vấn đề |
| `generation.finished` | INFO | case_count, groups_covered, duration_ms |
| `generation.failed` | ERROR | error_class, message (đã che) |
| `profile.health_check` | INFO | profile_id, http_status, duration_ms, ok |
| `url_guard.blocked` | WARNING | host, reason — **tín hiệu an ninh**, cần cảnh báo nếu lặp lại |
| `export.built` | INFO | generation_id, template_id, unmapped_columns |
| `auth.login_failed` | WARNING | username, ip |
| `credential.saved` / `credential.deleted` | INFO | user_id, profile_id — **không** kèm key |

### 7.4. Mã theo dõi request

`logging/middleware.py` sinh một `request_id` (UUID4) cho mỗi request, gắn vào `contextvars` để mọi
dòng log trong request đó tự mang theo, trả về trong header `X-Request-ID`, và **hiển thị trên trang
lỗi**. Khi QA báo lỗi, họ đọc mã đó cho dev — tra một lần ra đúng chuỗi log của phiên hỏng.

### 7.5. Nhật ký thao tác — bảng `audit_log`

Khác log ứng dụng ở chỗ: đây là **dữ liệu nghiệp vụ**, quản trị xem được trên giao diện, và phải
tồn tại lâu hơn log kỹ thuật.

Ghi qua `services/audit_service.py`, mỗi bản ghi gồm `user_id`, `action`, `target`, `result`,
`created_at`. Các thao tác bắt buộc ghi: đăng nhập thành công/thất bại, tạo-sửa-xoá bộ kết nối,
tạo-sửa-xoá hồ sơ mô hình, sửa bộ ngữ cảnh, nạp mẫu Excel, tạo-khoá người dùng, xoá lần sinh.

**Không** chứa nội dung tài liệu, **không** chứa key (đã ghi trong §5 của SRS). Thời gian giữ theo
`AUDIT_RETENTION_DAYS`, dọn bằng lệnh `python -m app.cli purge-audit`.

### 7.6. Mức log

`DEBUG` chỉ bật ở máy dev. Production chạy `INFO`. Ba sự kiện `schema_invalid`, `url_guard.blocked`,
`auth.login_failed` để mức `WARNING` vì chúng là tín hiệu cần theo dõi chứ không phải lỗi hệ thống —
đếm số lần trong một khoảng thời gian có ý nghĩa hơn từng dòng riêng lẻ.

---

## 8. Cấu hình

`app/config.py` — lớp `Settings` của `pydantic-settings`, đọc từ biến môi trường; **thiếu biến bắt
buộc thì ứng dụng không khởi động** (fail fast, không chạy với giá trị mặc định nguy hiểm).

| Biến | Bắt buộc | Ý nghĩa |
|---|---|---|
| `DATABASE_URL` | ✔ | Chuỗi kết nối PostgreSQL |
| `SECRET_KEY` | ✔ | Ký cookie phiên |
| `ENCRYPTION_KEY` | ✔ | Khoá Fernet mã hoá API key. **Mất khoá = mất toàn bộ key đã lưu** |
| `ALLOWED_MODEL_HOSTS` | ✔ | Danh sách miền/dải IP mà hồ sơ mô hình được gọi tới (NFR-S9) |
| `UPLOAD_DIR` | ✔ | Thư mục lưu file tải lên, ngoài web root |
| `TEMPLATE_DIR` | ✔ | Thư mục lưu mẫu Excel |
| `LOG_LEVEL` | | Mặc định `INFO`. `DEBUG` chỉ dùng ở máy dev |
| `LOG_FORMAT` | | `json` (mặc định) hoặc `console` cho môi trường phát triển |
| `LOG_MAX_FIELD_CHARS` | | Ngưỡng cắt trường dài trong log, mặc định `500` |
| `AUDIT_RETENTION_DAYS` | | Số ngày giữ bản ghi `audit_log`, mặc định `365` |
| `MAX_UPLOAD_MB` | | Mặc định `20` |

---

## 9. Cơ sở dữ liệu

Bảng và cột: xem **`docs/DATABASE.md`** (SRS §5 chỉ nêu ở mức nghiệp vụ). Quy ước bổ sung ở tầng mã:

- Một bảng = một file trong `models/`, tên file bằng tên bảng.
- Mọi bảng có `created_at`; bảng có sửa đổi thì thêm `updated_at` (mixin ở `models/base.py`).
- `generation_case` giữ **hai bản**: bản gốc mô hình sinh ra và bản người dùng sửa (cờ `is_edited`).
  Không ghi đè bản gốc — cần nó để đánh giá chất lượng mô hình ở giai đoạn 2.
- `audit_log` ghi *thao tác*, **không** ghi nội dung tài liệu và không ghi key.

Lệnh: `alembic revision --autogenerate -m "..."` rồi **đọc lại file sinh ra** trước khi
`alembic upgrade head`. Autogenerate hay bỏ sót đổi tên cột và ràng buộc.

---

## 10. Kiểm thử

| Loại | Vị trí | Nội dung |
|---|---|---|
| Đơn vị | `tests/unit/` | `payload_template`, `url_guard`, `template_mapper`, `masking`, `crypto`, bộ xử lý log |
| Tích hợp | `tests/integration/` | Provider (giả lập bằng `respx`), luồng sinh, xuất Excel |
| Đối chứng chất lượng | `tests/fixtures/` | Tài liệu BA mẫu + `CaseSet` viết tay tương ứng |

Bốn bài kiểm thử **không được phép hỏng**:

1. `test_url_guard.py` — `127.0.0.1`, `169.254.169.254`, tên miền phân giải về IP nội bộ, chuyển
   hướng sang máy khác: tất cả đều bị chặn (AC-S4).
2. `test_masking.py` — chạy hết một luồng sinh rồi tìm chuỗi key trong toàn bộ log: không được thấy
   (AC-S1). Bài này bắt luôn cả trường hợp lỡ ghi toàn văn tài liệu: kiểm tra không dòng log nào
   dài quá `LOG_MAX_FIELD_CHARS`.
3. `test_providers.py` — cả năm loại nhà cung cấp trả `CaseSet` hợp lệ (AC-F1, AC-F9).
4. `test_export.py` — sửa case rồi xuất, file Excel phải phản ánh bản đã sửa chứ không phải bản gốc
   (AC-F2).

Kiểm thử **không được gọi API mô hình thật** — tốn tiền và không ổn định. Dùng `respx`.

---

## 11. Chạy

```bash
# Cục bộ
cp .env.example .env          # điền ENCRYPTION_KEY, DATABASE_URL...
pip install -e ".[dev]"
alembic upgrade head
python -m app.cli create-admin
uvicorn app.main:app --reload

# Docker
cd deploy && docker compose up -d
docker compose exec app alembic upgrade head
docker compose exec app python -m app.cli create-admin
```

Sinh `ENCRYPTION_KEY`:
`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`

---

## 12. Truy vết yêu cầu → mã nguồn

| Yêu cầu (SRS) | Hiện thực chính |
|---|---|
| FR-1 Xác thực | `web/auth.py`, `security/password.py`, `models/user.py` |
| FR-2 Nhà cung cấp & API key | `web/settings.py`, `services/credential_service.py`, `security/crypto.py` |
| FR-3 Bộ ngữ cảnh | `services/context_service.py`, `web/admin.py`, `prompt/builder.py` |
| FR-4 Nạp tài liệu | `ingest/` |
| FR-5 Sinh testcase | `services/generation_service.py`, `prompt/`, `providers/` |
| FR-6 Lưới sửa | `web/generate.py`, `services/case_service.py`, `templates/partials/case_grid.html` |
| FR-7 Xuất Excel | `export/`, `export/templates/mau-testcase-mac-dinh.xlsx`, `scripts/build_default_template.py` |
| **Phong cách VLXP** | `models/generation.py` (`style_profile`, `case_prefix`), `prompt/system_vlxp.md`, `prompt/taxonomy_vlxp.md`, `export/excel_writer_vlxp.py`, `export/default_columns_vlxp.py`, `scripts/build_vlxp_template.py` (DEV-TCGEN-003) |
| FR-8 Lịch sử | `web/history.py`, `services/generation_service.py` |
| FR-9 Quản trị | `web/admin.py`, `app/cli.py` |
| **FR-10 Mô hình tuỳ chỉnh** | `providers/custom_provider.py`, `payload_template.py`, `url_guard.py`, `web/profiles.py`, `services/profile_service.py` |
| NFR-S1, S2 | `security/crypto.py`, `security/masking.py`, `logging/processors.py` (bộ che đặt trước renderer) |
| Nhật ký thao tác | `services/audit_service.py`, `models/audit_log.py`, `app/cli.py` (purge-audit) |
| NFR-S9, S10 | `providers/url_guard.py`, `providers/payload_template.py` |

---

## 13. Phong cách đầu ra VLXP (DEV-TCGEN-003)

`generation.style_profile ∈ {default, vlxp}` chọn ở màn sinh (UI-02), chảy xuyên **prompt +
schema + export**. Bất biến: `default` giữ nguyên hành vi cũ; nhánh `vlxp` chỉ kích hoạt khi cờ bật.

- **Prompt** (`prompt/builder.py`): `SEED_SYSTEMS["vlxp"]` + `SEED_TAXONOMY_VLXP`. Title `Kiểm tra X`,
  kỳ vọng mirror bước, ma trận biến thể, cây section theo component.
- **Schema** (`schemas/case.py`): `TestCase.section`, `CaseSet.case_prefix`; `code` nhận thêm dạng
  `<PREFIX>_<số>` và rỗng; `renumber(style)` tuần tự cho vlxp. Lưu qua `generation_case.section` +
  `generation.case_prefix`.
- **Export** (`export/excel_writer_vlxp.py`): mẫu `mau-testcase-vlxp.xlsx` (skeleton dòng 1–10,
  COUNTIF sống, header 2 tầng Chrome/Lần 1–3, cột KQ hiện tại/Mã lỗi/Ghi chú). Writer chèn dòng
  section theo cây, ghi **công thức** ở cột mã. Mẫu VLXP là builtin thứ hai tham chiếu theo đường
  dẫn, **không** đặt `is_default` — không phá mẫu 12 cột chuẩn.

---

## Phụ lục — Lịch sử sửa đổi

| Phiên bản | Ngày | Nội dung | Người sửa |
|---|---|---|---|
| 1.0 | 2026-08-24 | Bản đầu, đi kèm SRS v1.1 | |
| 1.1 | 2026-08-24 | Mẫu Excel mặc định: thêm `export/templates/`, `scripts/build_default_template.py`; đi kèm SRS v1.2 | |
| 1.2 | 2026-08-24 | Đồng bộ với mã nguồn đã hiện thực: bỏ tầng `repositories/` (chưa cần), `schemas/` chỉ còn `case.py`, thêm `providers/json_path.py` và hai tệp hạt giống trong `prompt/` | |
| 1.3 | 2026-08-27 | Phong cách đầu ra VLXP (DEV-TCGEN-003): thêm `style_profile`/`case_prefix` (Generation), `section` (generation_case), seed `prompt/*_vlxp.md`, `export/default_columns_vlxp.py` + `excel_writer_vlxp.py`, `scripts/build_vlxp_template.py`; migration 0009/0010 | |
