# TestCase Generator

Ứng dụng web nội bộ giúp QA/BA sinh **tài liệu testcase thủ công** từ tài liệu nghiệp vụ bằng mô
hình ngôn ngữ lớn, rồi xuất ra Excel theo mẫu của công ty.

| | |
|---|---|
| Yêu cầu | [`docs/SRS.md`](docs/SRS.md) — làm gì, vì sao |
| Cơ sở dữ liệu | [`docs/DATABASE.md`](docs/DATABASE.md) — bảng, cột, ràng buộc |
| Giao diện | [`docs/UI.md`](docs/UI.md) — 15 màn hình |
| Mã nguồn | [`docs/CODEBASE.md`](docs/CODEBASE.md) — code ở đâu |
| Triển khai | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — Docker, CI/CD, sao lưu |

## Luồng

```
Tài liệu nghiệp vụ                                     File Excel testcase
(text / .docx / .pdf / .xlsx / ảnh)                    (theo mẫu công ty)
        │                                                       ▲
        ▼                                                       │
  Nạp tài liệu ──▶ Sinh case (LLM) ──▶ Lưới sửa được ──▶ Xuất Excel
                        ▲                    │
              Bộ ngữ cảnh dự án              ▼
              + Taxonomy A–H            Lưu lịch sử
```

Điểm cốt lõi: mô hình **bắt buộc trả JSON đúng lược đồ** `CaseSet` bằng cơ chế ép định dạng riêng
của từng nhà cung cấp (tool use / `response_format` / `responseSchema`), không bóc tách từ markdown.

## Chạy cục bộ

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
#   → điền vào ENCRYPTION_KEY trong .env

docker run -d --name tcgen-pg -e POSTGRES_DB=tcgen -e POSTGRES_USER=tcgen \
  -e POSTGRES_PASSWORD=tcgen -p 55432:5432 postgres:16-alpine

alembic upgrade head
python -m app.cli create-admin
uvicorn app.main:app --reload
```

Mở http://127.0.0.1:8000 — đăng nhập rồi vào **Cài đặt** thêm bộ kết nối mô hình trước khi sinh.

Mọi lệnh phải chạy **từ thư mục gốc dự án** — `.env`, `UPLOAD_DIR`, `TEMPLATE_DIR` đều là đường dẫn
tương đối; chạy từ chỗ khác thì ứng dụng báo thiếu năm biến bắt buộc.

### Windows

psycopg bất đồng bộ từ chối `ProactorEventLoop` — vòng lặp mặc định của Windows — nên uvicorn cần
chỉ định vòng lặp kiểu selector (xem `app/eventloop.py`):

```bash
uvicorn app.main:app --reload --loop app.eventloop:new_event_loop
```

`python -m app.cli` và `pytest` đã tự xử lý, không cần cờ gì thêm.

## Kiểm thử

```bash
pytest -q                                   # 107 bài
ruff check . && ruff format --check .
mypy app/providers app/schemas app/export
```

Kiểm thử **không gọi API mô hình thật** — dùng `respx` giả lập. Bốn bài không được phép hỏng:

| Bài | Bảo vệ điều gì |
|---|---|
| `tests/unit/test_url_guard.py` | Chặn SSRF: loopback, metadata máy ảo, mạng riêng chưa khai báo |
| `tests/unit/test_masking.py` | Không dòng log nào chứa API key hay toàn văn tài liệu |
| `tests/integration/test_providers.py` | Cả năm loại nhà cung cấp trả `CaseSet` hợp lệ |
| `tests/unit/test_export.py` | File Excel phản ánh **bản đã sửa**, không phải bản gốc |
| `tests/unit/test_templates.py` | Thẻ HTML trong template cân bằng — một `</div>` thừa làm tràn bố cục mà mắt khó bắt |

## Cấu trúc

```
app/
├── web/          Tầng HTTP — không có logic nghiệp vụ
├── services/     Tầng nghiệp vụ — không import FastAPI
├── models/       ORM, một bảng một file
├── schemas/      ⭐ case.py — CaseSet, trục xoay của cả hệ thống
├── providers/    ⭐ Cổng duy nhất ra mô hình + url_guard chống SSRF
├── prompt/       ⭐ Nơi quyết định chất lượng đầu ra
├── ingest/       Tài liệu → văn bản + ảnh
├── export/       Ghi CaseSet vào workbook + mẫu mặc định
├── security/     Mã hoá key, băm mật khẩu, che bí mật, CSRF
├── logging/       Bộ che bí mật đặt TRƯỚC renderer
└── templates/    Jinja2 + HTMX, tệp tĩnh tự host, không có bước biên dịch
```

## Thêm một nhà cung cấp mô hình

Đúng bốn bước, không đụng file nào khác:

1. Tạo `app/providers/<tên>_provider.py`, hiện thực giao thức `LLMProvider`.
2. Đăng ký `kind` trong `app/providers/registry.py`.
3. Thêm test trong `tests/integration/test_providers.py` (dùng `respx`).
4. Thêm trường cấu hình mới vào `app/schemas/profile.py` **và** một bản di trú Alembic.

Với model chỉ khác điểm cuối (M2) hoặc khác hình dạng request/response (M3) thì **không viết code** —
người dùng tự khai báo hồ sơ trên màn Hồ sơ mô hình.

Gateway tương thích OpenAI mà muốn cho vào nhóm gắn sẵn (OpenCode Zen/Go) thì càng ngắn: thêm base
URL vào `DEFAULT_BASE_URLS` + một nhánh trong `_build_builtin`, thêm mã vào `BUILTIN_CHOICES`
(`app/web/profiles.py`), và một bản di trú seed hồ sơ kèm miền vào `allowed_model_host` — thiếu
miền là `url_guard` chặn. Không có file provider mới.

## Bí mật

`ENCRYPTION_KEY` mã hoá API key của người dùng. **Mất khoá là mất toàn bộ key đã lưu** — lưu vào
trình quản lý mật khẩu của nhóm, tối thiểu hai người giữ. Không commit `.env`.
