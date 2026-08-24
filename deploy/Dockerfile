# ---- tầng dựng ----
FROM python:3.12-slim AS builder
WORKDIR /build
RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH"
COPY pyproject.toml ./
COPY app/__init__.py ./app/__init__.py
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
# Tạo sẵn ĐIỂM GẮN volume thuộc quyền appuser. Không đóng gói dữ liệu người dùng —
# chỉ là thư mục rỗng; không có nó thì tiến trình chạy bằng người dùng thường
# không tạo được /app/storage lúc khởi động.
RUN mkdir -p /app/storage/uploads /app/storage/templates \
 && chown -R appuser:appuser /app/storage
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import httpx,sys; sys.exit(0 if httpx.get('http://127.0.0.1:8000/healthz').status_code==200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
