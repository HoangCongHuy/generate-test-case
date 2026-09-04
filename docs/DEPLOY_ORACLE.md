# Triển khai miễn phí trên Oracle Cloud Always Free

Mục tiêu: chạy toàn bộ app (FastAPI + Postgres + Nginx/TLS) trên **một VM miễn phí vĩnh
viễn** của Oracle Cloud, nối vào pipeline `.github/workflows/release.yml` sẵn có để mỗi
lần **push code lên nhánh `main`** tự động deploy. Chi phí LLM đã là **BYOK** (mỗi user tự nhập API key, lưu mã
hoá) nên host không trả tiền AI — chỉ còn hạ tầng, và hạ tầng ở đây bằng 0đ.

> Ràng buộc bắt buộc nhớ: sinh case chạy nền **trong tiến trình** (`app/web/generate.py`
> dùng `BackgroundTasks`). Instance **phải luôn bật CPU** — không dùng được nền tảng
> scale-to-zero. VM Oracle luôn chạy nên thoả điều kiện này.

---

## 0. Chọn shape

| Shape | CPU | RAM | Ghi chú |
|---|---|---|---|
| **VM.Standard.A1.Flex (ARM)** ✅ khuyến nghị | tới 4 vCPU | tới 24GB | Cần image multi-arch — đã bật ở `release.yml` (`platforms: linux/amd64,linux/arm64`). Rộng rãi, không cần swap. |
| VM.Standard.E2.1.Micro (AMD/x86) | 1 vCPU | 1GB | Khớp image amd64 kể cả khi chưa multi-arch, nhưng **chật** → bật swap + `--workers 1` (xem §8). |

Phần dưới mặc định ARM A1. Nhánh AMD-micro ghi rõ ở §8.

OS image: **Canonical Ubuntu 22.04 (hoặc 24.04)**.

---

## 1. Tạo VM + mở cổng mạng

1. Oracle Console → *Compute → Instances → Create*. Chọn shape ở §0, image Ubuntu, dán
   SSH public key của bạn.
2. **Security List** (VCN → Subnet → Security List mặc định) → thêm Ingress Rules:
   - `0.0.0.0/0` TCP **80**
   - `0.0.0.0/0` TCP **443**
3. **iptables trong VM** — ảnh Ubuntu của Oracle chặn sẵn mọi cổng ngoài 22. Bắt buộc mở,
   nếu không nginx không nhận được request dù Security List đã mở:
   ```bash
   sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80  -j ACCEPT
   sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
   sudo netfilter-persistent save
   ```

---

## 2. Cài Docker

```bash
sudo apt-get update && sudo apt-get install -y ca-certificates curl
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER && newgrp docker   # dùng docker không cần sudo
```

---

## 3. Domain + TLS (miễn phí)

`deploy/nginx.conf` yêu cầu cert tại `/etc/nginx/certs/{fullchain,privkey}.pem`.

1. **Domain miễn phí**: đăng ký ở [DuckDNS](https://www.duckdns.org) → ví dụ
   `tcgen.duckdns.org`, trỏ về IP public của VM. (Có domain riêng thì trỏ A record như bình thường.)
2. **Cert Let's Encrypt** bằng certbot standalone (chạy một lần, cổng 80 phải trống):
   ```bash
   sudo apt-get install -y certbot
   sudo certbot certonly --standalone -d tcgen.duckdns.org --agree-tos -m ban@example.com -n
   ```
3. Copy cert vào thư mục app đọc được (nginx chạy trong container, mount `./certs`):
   ```bash
   sudo mkdir -p /opt/testcase-gen/certs
   sudo cp /etc/letsencrypt/live/tcgen.duckdns.org/fullchain.pem /opt/testcase-gen/certs/
   sudo cp /etc/letsencrypt/live/tcgen.duckdns.org/privkey.pem   /opt/testcase-gen/certs/
   ```
4. **Tự gia hạn** (cert LE sống 90 ngày) — thêm vào cron ở §7.

---

## 4. Chuẩn bị thư mục deploy `/opt/testcase-gen`

Pipeline `deploy` job chạy `cd /opt/testcase-gen` rồi `docker compose ...`. Thư mục chỉ cần
2 file cấu hình **không bí mật** (`docker-compose.yml`, `nginx.conf`) + thư mục dữ liệu.
**`.env` và `secrets/db_password` KHÔNG tạo tay** — pipeline tự sinh chúng từ GitHub Secrets
ở mỗi lần deploy (xem §5–§6).

```bash
sudo mkdir -p /opt/testcase-gen && sudo chown $USER /opt/testcase-gen
cd /opt/testcase-gen
# 2 file cấu hình lấy từ repo (thay OWNER/REPO):
curl -fsSLO https://raw.githubusercontent.com/OWNER/REPO/main/deploy/docker-compose.yml
curl -fsSLO https://raw.githubusercontent.com/OWNER/REPO/main/deploy/nginx.conf
mkdir -p secrets storage/uploads storage/templates
```

`certs/` đã tạo ở §3.

---

## 5. Khai báo GitHub Secrets — nguồn sự thật của `.env`

Bí mật nằm ở GitHub, không nằm trên VM. Deploy job (`release.yml`) forward chúng qua SSH
bằng `envs:` (không nội suy vào chuỗi lệnh, tránh lộ log) rồi **ghi `.env` +
`secrets/db_password` trên VM** trước khi `docker compose up`.

**Sinh khoá một lần** (chạy ở máy bất kỳ có Python + `cryptography`):

```bash
python3 - <<'PY'
from cryptography.fernet import Fernet
import secrets
print("APP_ENCRYPTION_KEY =", Fernet.generate_key().decode())
print("APP_SECRET_KEY     =", secrets.token_urlsafe(48))
print("DB_PASSWORD        =", secrets.token_urlsafe(24))   # URL-safe sẵn
PY
```

Vào GitHub repo → *Settings → Secrets and variables → Actions* → tạo:

| Secret | Giá trị |
|---|---|
| `DEPLOY_HOST` | IP public của VM |
| `DEPLOY_USER` | user SSH (vd `ubuntu`) |
| `DEPLOY_SSH_KEY` | private key khớp key đã dán khi tạo VM |
| `APP_SECRET_KEY` | khoá ký session (từ lệnh trên) |
| `APP_ENCRYPTION_KEY` | khoá Fernet mã hoá API key user (từ lệnh trên) |
| `DB_PASSWORD` | mật khẩu Postgres — **chỉ ký tự URL-safe** (chữ/số/`-`/`_`) |
| `GHCR_PULL_TOKEN` | PAT `read:packages` — **bỏ qua nếu package GHCR đã public** |

Tạo môi trường `production` (workflow dùng `environment: production`); đặt các secret trên
ở cấp repo hoặc trong environment này.

> **Cực kỳ quan trọng — sinh một lần, giữ mãi mãi:**
> - `APP_ENCRYPTION_KEY` đổi = **mất toàn bộ API key user đã lưu** (không giải mã lại được).
> - `DB_PASSWORD` chỉ áp dụng lúc Postgres khởi tạo volume lần đầu; đổi secret sau đó
>   **không** đổi mật khẩu DB thật (phải `ALTER USER` tay). Chốt trước lần deploy đầu.
> Lưu cả 3 vào password manager của nhóm, tối thiểu 2 người giữ (ARCHITECTURE §11).

> AI free cho user: `.env` do CI sinh đã sẵn `generativelanguage.googleapis.com` (Gemini
> free tier). Muốn thêm host (vd `openrouter.ai`) thì sửa dòng `ALLOWED_MODEL_HOSTS` trong
> `release.yml`, hoặc thêm ngay trong UI quản trị sau khi chạy — runtime lấy danh sách host
> từ CSDL, `.env` chỉ là giá trị hạt giống.

---

## 6. Deploy lần đầu

Image ở GHCR. Repo public thì làm **package GHCR public** (GitHub → Packages → package →
Settings → Change visibility → Public) để khỏi cần `GHCR_PULL_TOKEN`.

Xong §3 (certs) và §5 (secrets) rồi **đẩy code lên `main`** — CI làm hết phần còn lại:

```bash
git push origin main
```

Pipeline: build multi-arch → push GHCR → SSH vào VM → **ghi `.env` + `secrets/db_password`
từ Secrets** → `alembic upgrade head` (container dùng-một-lần, an toàn nếu migrate hỏng) →
`docker compose up -d` (app + db + nginx) → kiểm tra `healthy`.

Actions xanh xong, SSH vào VM tạo tài khoản quản trị đầu tiên (mật khẩu nhập tay nên không
để trong CI được):

```bash
cd /opt/testcase-gen
docker compose run --rm app python -m app.cli create-admin
```

Kiểm tra:
```bash
curl -k https://localhost/healthz     # {"status":"ok"}
docker compose ps                     # app healthy, db healthy, nginx up
```
Mở `https://tcgen.duckdns.org` → đăng nhập admin → đổi mật khẩu tạm (app ép đổi lần đầu).

Từ đây: mỗi lần `git push origin main` là một lần deploy tự động, `.env` luôn được đồng bộ
lại từ GitHub Secrets.

---

## 7. Cron: dọn dữ liệu + gia hạn cert

Từ `deploy/crontab.example`, thêm gia hạn TLS. `sudo tee /etc/cron.d/tcgen`:

```cron
# backup DB
0 2 * * * root docker compose -f /opt/testcase-gen/docker-compose.yml exec -T db \
  pg_dump -U tcgen tcgen | gzip > /opt/backup/tcgen-$(date +\%F).sql.gz
# dọn file/nhật ký quá hạn
30 2 * * * root docker compose -f /opt/testcase-gen/docker-compose.yml exec -T app python -m app.cli purge-uploads
40 2 * * * root docker compose -f /opt/testcase-gen/docker-compose.yml exec -T app python -m app.cli purge-audit
# đánh dấu lần sinh treo (mỗi 10')
*/10 * * * * root docker compose -f /opt/testcase-gen/docker-compose.yml exec -T app python -m app.cli reap-stale-generations
# gia hạn cert + nạp lại (mỗi tuần)
0 3 * * 1 root certbot renew --quiet --deploy-hook '\
  cp /etc/letsencrypt/live/tcgen.duckdns.org/fullchain.pem /opt/testcase-gen/certs/ && \
  cp /etc/letsencrypt/live/tcgen.duckdns.org/privkey.pem /opt/testcase-gen/certs/ && \
  docker compose -f /opt/testcase-gen/docker-compose.yml restart nginx'
```
```bash
sudo mkdir -p /opt/backup
```

---

## 8. Nhánh AMD micro (1GB RAM)

Chỉ áp dụng nếu chọn `E2.1.Micro`. 1GB không đủ cho Postgres + 2 uvicorn worker → làm 2 việc:

1. **Bật swap 2GB**:
   ```bash
   sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
   sudo mkswap /swapfile && sudo swapon /swapfile
   echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
   ```
2. **Giảm còn 1 worker**: `deploy/Dockerfile:30` sửa `--workers 2` → `--workers 1`
   (đây là sửa code — muốn giữ "0 sửa code" tuyệt đối thì dùng ARM A1 ở §0).

ARM A1 (24GB) không cần cả hai.

---

## Tổng chi phí

| Hạng mục | Chi phí |
|---|---|
| VM Oracle Always Free (ARM A1 4vCPU/24GB) | 0đ vĩnh viễn |
| Postgres (container trên cùng VM) | 0đ |
| Đĩa 200GB block storage (trong hạn free) | 0đ |
| Domain DuckDNS + TLS Let's Encrypt | 0đ |
| LLM (BYOK — user tự trả; Gemini/OpenRouter có free tier) | 0đ với host |

**Tổng: 0đ.** Rủi ro duy nhất: Oracle đôi khi thu hồi instance Always Free nếu idle lâu —
giữ nó có tải nhẹ (chính cron reap-stale mỗi 10' cũng đủ) hoặc nâng lên Pay-As-You-Go
(vẫn giữ hạn free) để không bị reclaim.
