# Makefile cho testcase-gen (FastAPI + Uvicorn)
# Môi trường phát triển cục bộ: .venv + container Postgres tcgen-pg.

VENV        := .venv
PYTHON      := $(VENV)/bin/python
UVICORN     := $(VENV)/bin/uvicorn
ALEMBIC     := $(VENV)/bin/alembic
PIP         := $(VENV)/bin/pip
APP_MODULE  := app.main:app
HOST        := 0.0.0.0
PORT        := 8000
PG_CONTAINER:= tcgen-pg

.PHONY: help install db-start start stop status migrate

help:
	@echo "Các lệnh có sẵn:"
	@echo "  make install    Cài đặt/phát triển dependencies (dev)"
	@echo "  make db-start   Khởi động container Postgres tcgen-pg (nếu chưa có)"
	@echo "  make start      Chạy dev server (đảm bảo tcgen-pg đang chạy)"
	@echo "  make stop       Dừng dev server + dừng tcgen-pg"
	@echo "  make status     Kiểm tra tiến trình uvicorn và container tcgen-pg"
	@echo "  make migrate    Chạy database migration (alembic upgrade head)"

install:
	$(PIP) install -e ".[dev]"

db-start:
	@docker inspect $(PG_CONTAINER) >/dev/null 2>&1 || { \
		echo "→ Tạo container $(PG_CONTAINER)..."; \
		docker run -d --name $(PG_CONTAINER) \
			-e POSTGRES_DB=tcgen \
			-e POSTGRES_USER=tcgen \
			-e POSTGRES_PASSWORD=tcgen \
			-p 55432:5432 postgres:16-alpine; \
	}
	@docker start $(PG_CONTAINER) >/dev/null 2>&1 || true
	@echo "→ Đợi Postgres sẵn sàng..."
	@until docker exec $(PG_CONTAINER) pg_isready -U tcgen >/dev/null 2>&1; do sleep 1; done
	@echo "→ Container $(PG_CONTAINER) đã sẵn sàng."

start: db-start
	@echo "→ Khởi động dev server tại http://$(HOST):$(PORT)"
	$(UVICORN) $(APP_MODULE) --host $(HOST) --port $(PORT) --reload

stop:
	@echo "→ Dừng dev server..."
	-pkill -f "uvicorn $(APP_MODULE)"
	@echo "→ Dừng container $(PG_CONTAINER)..."
	-docker stop $(PG_CONTAINER) >/dev/null 2>&1 || true
	@echo "Đã dừng."

status:
	@echo "=== Uvicorn ==="
	@pgrep -af "uvicorn $(APP_MODULE)" || echo "Không có tiến trình uvicorn đang chạy."
	@echo "=== Postgres container ==="
	@docker ps --filter name=$(PG_CONTAINER) --format "table {{.Names}}\t{{.Status}}" || echo "Không có container $(PG_CONTAINER)."

migrate:
	$(ALEMBIC) upgrade head
