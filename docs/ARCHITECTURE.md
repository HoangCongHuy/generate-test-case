# Kiến trúc triển khai — TestCase Generator

| | |
|---|---|
| **Mã tài liệu** | ARC-TCGEN-001 |
| **Phiên bản** | 1.0 |
| **Ngày lập** | 2026-08-24 |
| **Đi kèm** | `docs/SRS.md` v1.4, `docs/CODEBASE.md` v1.2, `docs/DATABASE.md` v1.2, `docs/UI.md` v1.2 |

> Tài liệu này trả lời: **hệ thống chạy ở đâu, đóng gói thế nào, code đi từ GitHub tới máy chủ bằng
> đường nào.** Cấu trúc mã nguồn xem `CODEBASE.md`; yêu cầu nghiệp vụ xem `SRS.md`.

---

## 1. Phạm vi và giả định

| | |
|---|---|
| Quy mô | **Một máy chủ duy nhất** (Linux, nội bộ) |
| Người dùng | Vài chục QA/BA, không đồng thời cao |
| Mã nguồn | GitHub (repo riêng tư) |
| Đóng gói | Một image Docker duy nhất cho ứng dụng |
| Kho image | **GHCR** — `ghcr.io/<tổ-chức>/testcase-gen` |
| Tự động hoá | GitHub Actions: kiểm thử trên PR, dựng + triển khai khi gắn thẻ phiên bản |

**Chấp nhận có thời gian gián đoạn.** Một máy, một bản chạy — mỗi lần triển khai đứt khoảng 5–10
giây. Đây là công cụ nội bộ, không phải dịch vụ có cam kết mức phục vụ; đổi lấy sự đơn giản là
đánh đổi đúng ở quy mô này. Nếu sau này cần không gián đoạn thì xem §12.

---

## 2. Sơ đồ triển khai

```
        Người dùng (trình duyệt, mạng nội bộ)
                     │  HTTPS
                     ▼
┌────────────────────────────────────────────────────────┐
│  MÁY CHỦ NỘI BỘ  (Docker Engine + Docker Compose)      │
│                                                        │
│   ┌──────────┐    ┌──────────────┐    ┌────────────┐   │
│   │  nginx   │───▶│     app      │───▶│  postgres  │   │
│   │  :443    │    │  uvicorn     │    │   :5432    │   │
│   │  TLS     │    │  :8000       │    │  (chỉ nội  │   │
│   └──────────┘    └──────────────┘    │   bộ mạng) │   │
│        ▲                 │            └────────────┘   │
│        │                 │                   │         │
│   chỉ nginx mở      gọi ra API           volume:       │
│   ra ngoài          mô hình              pgdata        │
│                          │                   │         │
│   /opt/testcase-gen/     │            /opt/backup/     │
│     .env  (chmod 600)    │              pg_dump hằng ngày
│     storage/             │                             │
└──────────────────────────┼─────────────────────────────┘
                           ▼
        API nhà cung cấp mô hình (Anthropic/OpenAI/Gemini)
        hoặc gateway mô hình nội bộ (M2/M3 — FR-10)
```

Ba container, một mạng Docker nội bộ. **Chỉ `nginx` phơi cổng ra ngoài**; `app` và `postgres` không
map cổng lên máy chủ (`expose` chứ không `ports`), nên không ai chạm tới CSDL từ ngoài được.

---

## 3. Image Docker

Một image duy nhất cho ứng dụng, dựng nhiều tầng để image chạy không mang theo trình biên dịch.

```dockerfile
# ---- tầng dựng ----
FROM python:3.12-slim AS builder
WORKDIR /build
RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH"
COPY pyproject.toml ./
RUN pip install --no-cache-dir .

# ---- tầng chạy ----
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/venv/bin:$PATH"
RUN useradd --create-home --uid 10001 appuser
COPY --from=builder /venv /venv
WORKDIR /app
COPY --chown=appuser:appuser app/ ./app/
COPY --chown=appuser:appuser alembic/ ./alembic/
COPY --chown=appuser:appuser alembic.ini ./
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import httpx,sys; sys.exit(0 if httpx.get('http://127.0.0.1:8000/healthz').status_code==200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
```

Bốn quy tắc bắt buộc:

1. **Chạy bằng người dùng thường** (`appuser`, uid 10001), không phải `root`.
2. **Không nướng bí mật vào image.** Không `ENV ENCRYPTION_KEY=...`, không `COPY .env`. Bí mật chỉ
   đến lúc chạy qua `env_file` (§8).
3. **Không đóng gói `storage/`** — dữ liệu người dùng nằm ở volume trên máy chủ, image phải vứt đi
   và dựng lại được bất cứ lúc nào mà không mất gì.
4. **Có `HEALTHCHECK`** — CD dựa vào nó để biết bản mới sống hay chết (§7).

`.dockerignore` phải loại: `.git`, `tests/`, `docs/`, `storage/`, `.env`, `__pycache__`, `.venv`.

---

## 4. Compose trên máy chủ

Đặt tại `/opt/testcase-gen/docker-compose.yml`. Đây là file **chạy image có sẵn từ GHCR**, không
build tại chỗ — máy chủ không cần mã nguồn.

```yaml
services:
  app:
    image: ghcr.io/<tổ-chức>/testcase-gen:${IMAGE_TAG}
    restart: unless-stopped
    env_file: [.env]
    volumes:
      - ./storage:/app/storage
    expose: ["8000"]
    depends_on:
      db: { condition: service_healthy }

  db:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_DB: tcgen
      POSTGRES_USER: tcgen
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    secrets: [db_password]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U tcgen"]
      interval: 10s
      retries: 5

  nginx:
    image: nginx:alpine
    restart: unless-stopped
    ports: ["443:443", "80:80"]
    volumes:
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
      - ./certs:/etc/nginx/certs:ro
    depends_on: [app]

volumes:
  pgdata:

secrets:
  db_password:
    file: ./secrets/db_password
```

`IMAGE_TAG` đọc từ `/opt/testcase-gen/.env` — **đây chính là công tắc phiên bản**: đổi một dòng rồi
`docker compose up -d app` là chuyển bản, cũng là cách quay lui (§10).

---

## 5. Nhãn image và phiên bản

| Nhãn | Sinh khi nào | Dùng để |
|---|---|---|
| `v1.4.2` | Gắn thẻ git `v1.4.2` | **Nhãn duy nhất được chạy trên máy chủ** |
| `sha-a1b2c3d` | Mỗi lần đẩy lên `main` | Truy vết ngược về commit, thử nghiệm |
| `latest` | Đẩy lên `main` | Chỉ để tiện thử; **cấm dùng trong compose máy chủ** |

Cấm `latest` trên máy chủ vì nó biến "đang chạy bản nào" thành câu hỏi không trả lời được, và làm
việc quay lui thành đoán mò. Máy chủ luôn ghim một nhãn phiên bản cụ thể.

Quy ước phiên bản ngữ nghĩa: `MAJOR` khi đổi lược đồ `CaseSet` (vì nó phá tương thích dữ liệu cũ),
`MINOR` khi thêm chức năng, `PATCH` khi sửa lỗi.

---

## 6. CI — chạy trên mỗi Pull Request

`.github/workflows/ci.yml`

```yaml
name: CI
on:
  pull_request:
  push: { branches: [main] }

jobs:
  test:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:16-alpine
        env: { POSTGRES_PASSWORD: test, POSTGRES_DB: test }
        options: >-
          --health-cmd pg_isready --health-interval 10s --health-retries 5
        ports: ["5432:5432"]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12", cache: pip }
      - run: pip install -e ".[dev]"
      - run: ruff check .
      - run: ruff format --check .
      - run: mypy app/providers app/schemas app/export
      - run: alembic upgrade head
        env: { DATABASE_URL: postgresql+psycopg://postgres:test@localhost/test }
      - run: pytest -q
        env:
          DATABASE_URL: postgresql+psycopg://postgres:test@localhost/test
          ENCRYPTION_KEY: ${{ secrets.CI_FAKE_ENCRYPTION_KEY }}
```

`alembic upgrade head` chạy **trên CSDL rỗng** ở mỗi lần CI — bắt được bản di trú hỏng trước khi nó
tới máy chủ. Kiểm thử **không gọi API mô hình thật** (dùng `respx`), nên CI không cần key thật và
không tốn tiền.

---

## 7. CD — dựng image và triển khai

Kích hoạt bằng **gắn thẻ phiên bản**, không phải mỗi lần đẩy lên `main`. Triển khai phải là hành
động có chủ đích.

`.github/workflows/release.yml`

```yaml
name: Release
on:
  push:
    tags: ["v*.*.*"]

concurrency:
  group: deploy-production
  cancel-in-progress: false        # KHÔNG huỷ giữa chừng — tránh đứt khi đang di trú CSDL

jobs:
  build:
    runs-on: ubuntu-latest
    permissions: { contents: read, packages: write }
    outputs: { tag: ${{ steps.meta.outputs.version }} }
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - id: meta
        uses: docker/metadata-action@v5
        with:
          images: ghcr.io/${{ github.repository }}
          tags: |
            type=semver,pattern={{version}}
            type=sha,prefix=sha-
      - uses: docker/build-push-action@v6
        with:
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          cache-from: type=gha
          cache-to: type=gha,mode=max

  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment: production          # bật "required reviewers" nếu muốn duyệt tay
    steps:
      - uses: appleboy/ssh-action@v1
        with:
          host: ${{ secrets.DEPLOY_HOST }}
          username: ${{ secrets.DEPLOY_USER }}
          key: ${{ secrets.DEPLOY_SSH_KEY }}
          script: |
            set -euo pipefail
            cd /opt/testcase-gen
            echo "${{ secrets.GHCR_PULL_TOKEN }}" | docker login ghcr.io -u ${{ github.actor }} --password-stdin
            sed -i "s/^IMAGE_TAG=.*/IMAGE_TAG=${{ needs.build.outputs.tag }}/" .env
            docker compose pull app
            docker compose run --rm app alembic upgrade head
            docker compose up -d app
            sleep 8
            docker compose ps app | grep -q healthy || { echo "BẢN MỚI KHÔNG KHOẺ"; exit 1; }
            docker image prune -f
```

**Thứ tự ba lệnh cuối là điểm dễ sai nhất.** Di trú CSDL chạy bằng container dùng-một-lần
(`run --rm`) **trước khi** thay container `app`. Nếu di trú hỏng, bản cũ vẫn đang chạy và người dùng
không thấy gì bất thường — thất bại dừng lại ở CI/CD chứ không rơi vào mặt người dùng.

**Chọn cách kết nối tới máy chủ:** dùng SSH từ runner của GitHub (như trên) thay vì cài self-hosted
runner trên chính máy chủ. Self-hosted runner đơn giản hơn nhưng cho phép mọi workflow thực thi lệnh
trên máy chạy thật — đổi lấy tiện lợi bằng một lỗ hổng quyền quá rộng. Khoá SSH triển khai là khoá
riêng, chỉ dùng cho việc này, và giới hạn lệnh được phép nếu hạ tầng cho phép.

---

## 8. Bí mật nằm ở đâu

Đây là bảng phải đọc kỹ nhất trong tài liệu.

| Bí mật | Nơi lưu | **Không bao giờ** nằm ở |
|---|---|---|
| `ENCRYPTION_KEY` (Fernet) | `/opt/testcase-gen/.env` trên máy chủ, `chmod 600` + trình quản lý mật khẩu của nhóm | GitHub Secrets, image, git |
| `SECRET_KEY` (cookie) | Như trên | Như trên |
| Mật khẩu PostgreSQL | `/opt/testcase-gen/secrets/db_password` | git, image |
| API key của người dùng | Bảng `api_credential`, mã hoá Fernet | log, phản hồi API, bản sao lưu dạng rõ |
| `DEPLOY_SSH_KEY`, `DEPLOY_HOST`, `GHCR_PULL_TOKEN` | GitHub Secrets | máy chủ |

**Nguyên tắc phân đôi:** bí mật *của ứng dụng* chỉ tồn tại trên máy chủ; bí mật *để triển khai* chỉ
tồn tại trong GitHub. Không giao nhau. GitHub Actions **không được** biết `ENCRYPTION_KEY` — nếu nó
biết, thì mọi người có quyền sửa workflow đều đọc được toàn bộ API key của người dùng.

---

## 9. Di trú CSDL khi triển khai

Một máy, một bản chạy, nhưng trong lúc `docker compose up -d app` vẫn có khoảnh khắc bản cũ và lược
đồ mới cùng tồn tại. Vì vậy **mọi bản di trú phải tương thích ngược một bậc**:

| Việc cần làm | Cách làm đúng |
|---|---|
| Thêm cột | Thêm cột cho phép `NULL` hoặc có giá trị mặc định. Không `NOT NULL` ngay |
| Xoá cột | Tách hai lần phát hành: bản A ngừng dùng cột, bản B mới xoá |
| Đổi tên cột | Không đổi tên. Thêm cột mới → chép dữ liệu → bỏ cột cũ ở lần phát hành sau |
| Đổi kiểu dữ liệu | Cột mới + chép + đổi mã đọc, rồi mới bỏ cột cũ |

Bản di trú làm mất dữ liệu (`DROP COLUMN`, `DROP TABLE`) phải được ghi rõ trong mô tả thẻ phát hành
và **sao lưu thủ công trước khi chạy**.

---

## 10. Quay lui

```bash
cd /opt/testcase-gen
sed -i "s/^IMAGE_TAG=.*/IMAGE_TAG=v1.4.1/" .env    # nhãn bản trước
docker compose up -d app
```

Khoảng 10 giây, không cần GitHub.

**Điều phải nói thẳng: cách này quay lui *mã nguồn*, không quay lui *lược đồ CSDL*.** Alembic có
`downgrade` nhưng chạy nó trên dữ liệu thật là rủi ro mất dữ liệu. Chính vì vậy quy tắc tương thích
ngược ở §9 là bắt buộc — nó là thứ khiến việc quay lui mã nguồn an toàn mà không phải đụng vào CSDL.
Nếu một bản phát hành phá vỡ quy tắc đó thì con đường quay lui duy nhất là phục hồi từ bản sao lưu.

---

## 11. Sao lưu và phục hồi

```bash
# /etc/cron.d/tcgen-backup — 02:00 hằng ngày
0 2 * * * root docker compose -f /opt/testcase-gen/docker-compose.yml exec -T db \
  pg_dump -U tcgen tcgen | gzip > /opt/backup/tcgen-$(date +\%F).sql.gz
```

Ba thứ phải sao lưu, thiếu một là không phục hồi được:

| Thứ | Cách | Nếu mất |
|---|---|---|
| CSDL | `pg_dump` hằng ngày, giữ 14 bản | Mất toàn bộ lịch sử và testcase đã sinh |
| `/opt/testcase-gen/storage/` | `rsync` hằng ngày | Mất mẫu Excel và file người dùng tải lên |
| **`ENCRYPTION_KEY`** | Trình quản lý mật khẩu của nhóm, tối thiểu hai người giữ | **Toàn bộ API key đã lưu thành rác không giải mã được** — mọi người phải nhập lại key |

Dòng cuối là chỗ dễ mất nhất và ít ai nghĩ tới: sao lưu CSDL đầy đủ nhưng mất khoá thì cột
`api_key_encrypted` vô dụng vĩnh viễn. Không phải thảm hoạ (người dùng nhập lại key), nhưng là sự cố
mất niềm tin, và hoàn toàn tránh được.

**Kiểm tra phục hồi mỗi quý** — bản sao lưu chưa từng phục hồi thử thì chưa phải bản sao lưu.

---

## 12. Chưa làm và khi nào cần

| Chưa làm | Dấu hiệu cần làm |
|---|---|
| Nhiều bản chạy / cân bằng tải | Vượt ~50 người dùng đồng thời, hoặc không chấp nhận gián đoạn khi triển khai |
| Triển khai không gián đoạn (blue-green) | Người dùng phàn nàn về đứt quãng lúc phát hành |
| Kubernetes | Không phải bây giờ. Một máy + Compose phục vụ tốt quy mô này; thêm k8s là thêm một hệ thống phải vận hành |
| Hàng đợi tác vụ (Celery/Redis) | Nhiều người bấm sinh cùng lúc và phải xếp hàng chờ nhau |
| Thu thập log tập trung | Khi đọc `docker compose logs` không còn đủ để lần ra sự cố |
| Cảnh báo tự động | Khi có người thật sự trực vận hành để nhận cảnh báo |

Điểm chung: **thêm khi có triệu chứng thật, không thêm vì đề phòng.** Mỗi mảnh hạ tầng thêm vào là
một thứ nữa phải hiểu, phải vá và phải sửa lúc nửa đêm.

---

## Phụ lục — Việc chuẩn bị máy chủ lần đầu

```bash
# 1. Cài Docker Engine + Compose plugin
# 2. Tạo cây thư mục
sudo mkdir -p /opt/testcase-gen/{storage,secrets,certs} /opt/backup
cd /opt/testcase-gen

# 3. Sinh bí mật
openssl rand -base64 32 > secrets/db_password
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
#    → chép vào .env: ENCRYPTION_KEY=...  VÀ lưu vào trình quản lý mật khẩu của nhóm

# 4. Tạo .env (chmod 600), đặt IMAGE_TAG bản đầu
chmod 600 .env
chmod 700 secrets

# 5. Đặt docker-compose.yml và nginx.conf, chứng chỉ TLS vào certs/

# 6. Chạy lần đầu
docker compose run --rm app alembic upgrade head
docker compose up -d
docker compose exec app python -m app.cli create-admin
```

---

## Phụ lục — Lịch sử sửa đổi

| Phiên bản | Ngày | Nội dung | Người sửa |
|---|---|---|---|
| 1.0 | 2026-08-24 | Bản đầu: một máy chủ, GHCR, GitHub Actions CI/CD | |
