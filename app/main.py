"""Khởi tạo FastAPI: middleware, router, xử lý lỗi."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.sessions import SessionMiddleware

from app.config import get_settings
from app.db import dispose_engine, get_sessionmaker
from app.deps import SESSION_USER_KEY, render
from app.logging.middleware import RequestContextMiddleware
from app.logging.setup import configure_logging, get_logger
from app.models.user import User
from app.web import admin, auth, generate, history, profiles
from app.web import settings as settings_routes

ERROR_TEXT = {
    403: ("Không có quyền", "Bạn không có quyền xem nội dung này."),
    404: ("Không tìm thấy trang", "Đường dẫn bạn mở không tồn tại hoặc đã bị xoá."),
    500: ("Hệ thống gặp sự cố", "Hệ thống gặp sự cố. Sự việc đã được ghi lại."),
}

# Đường dẫn không bị chặn bởi màn đổi mật khẩu bắt buộc (UI-11)
FREE_PATHS = ("/login", "/logout", "/password/change", "/static", "/healthz")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging(get_settings())
    get_logger().info("app.started")
    yield
    await dispose_engine()


def create_app() -> FastAPI:
    app_settings = get_settings()
    configure_logging(app_settings)

    app = FastAPI(
        title="TestCase Generator",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    async def enforce_password_change(request: Request, call_next):
        """FR-1.9 — chưa đổi mật khẩu tạm thì mọi đường dẫn khác đều về UI-11."""
        if request.url.path.startswith(FREE_PATHS):
            return await call_next(request)
        user_id = request.session.get(SESSION_USER_KEY)
        if user_id:
            async with get_sessionmaker()() as session:
                user = await session.get(User, int(user_id))
            if user is not None and user.must_change_password:
                return RedirectResponse("/password/change", status_code=303)
            request.state.user = user
        return await call_next(request)

    # Thứ tự có chủ đích: middleware thêm SAU nằm NGOÀI. Cần request_id ở ngoài cùng,
    # rồi tới phiên, rồi mới tới bộ chặn đổi mật khẩu — bộ này đọc request.session nên
    # bắt buộc phải nằm TRONG SessionMiddleware.
    app.add_middleware(BaseHTTPMiddleware, dispatch=enforce_password_change)
    app.add_middleware(
        SessionMiddleware,
        secret_key=app_settings.secret_key,
        session_cookie="tcgen_session",
        max_age=app_settings.session_max_age_s,
        same_site="lax",
        https_only=False,
    )
    app.add_middleware(RequestContextMiddleware)
    app.mount("/static", StaticFiles(directory="app/static"), name="static")

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 401:
            return RedirectResponse("/login", status_code=303)
        heading, default_message = ERROR_TEXT.get(
            exc.status_code, ("Có lỗi xảy ra", "Yêu cầu không thực hiện được.")
        )
        return render(
            request,
            "errors/error.html",
            {
                "status_code": exc.status_code,
                "heading": heading,
                "message": exc.detail if isinstance(exc.detail, str) else default_message,
                "request_id": getattr(request.state, "request_id", None),
            },
            status_code=exc.status_code,
        )

    @app.exception_handler(Exception)
    async def unhandled_error(request: Request, exc: Exception):
        get_logger().error("app.unhandled", error_class=type(exc).__name__, message=str(exc))
        heading, message = ERROR_TEXT[500]
        return render(
            request,
            "errors/error.html",
            {
                "status_code": 500,
                "heading": heading,
                "message": message,
                "request_id": getattr(request.state, "request_id", None),
            },
            status_code=500,
        )

    @app.get("/healthz", include_in_schema=False)
    async def healthz():
        return {"status": "ok"}

    for router in (
        auth.router,
        generate.router,
        history.router,
        settings_routes.router,
        profiles.router,
        admin.router,
    ):
        app.include_router(router)
    return app


app = create_app()
