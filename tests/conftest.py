"""Cấu hình chung cho kiểm thử.

Kiểm thử **không gọi API mô hình thật** — tốn tiền và không ổn định (CODEBASE §10).
"""

from __future__ import annotations

import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://tcgen:tcgen@localhost:55432/tcgen")
os.environ.setdefault("SECRET_KEY", "test-secret")
os.environ.setdefault("ENCRYPTION_KEY", "kSDvZC7-3Ug8s0zbEBJf3aBmKDpsdvcQAgpTk8YXtA0=")
os.environ.setdefault("UPLOAD_DIR", "./storage/uploads")
os.environ.setdefault("TEMPLATE_DIR", "./storage/templates")
os.environ.setdefault("ALLOWED_MODEL_HOSTS", "api.anthropic.com,api.openai.com")

import pytest  # noqa: E402

from app.eventloop import new_event_loop  # noqa: E402
from app.schemas.case import CaseSet, ErrorMessage, SkippedGroup, TestCase  # noqa: E402


def pytest_asyncio_loop_factories(config, item):
    """pytest-asyncio tự dựng vòng lặp, không đi qua `app.eventloop.run` — xem module đó."""
    return {"selector": new_event_loop}


@pytest.fixture
def case_set() -> CaseSet:
    return CaseSet(
        screen_name="Sửa danh mục chương trình đào tạo",
        ticket="VLMS-3154",
        general_preconditions=["Đăng nhập bằng tài khoản quản trị hệ thống"],
        skipped_groups=[SkippedGroup(group="H", reason="Tài liệu không mô tả ảnh hưởng chéo")],
        error_messages=[
            ErrorMessage(field="Đơn vị áp dụng", message="(chưa xác định — cần đối chiếu)")
        ],
        cases=[
            TestCase(
                code="TC-E1",
                group="E",
                title="Lưu danh mục thuộc TH2",
                precondition="Mở màn sửa",
                steps=["Mở màn", "Đổi giá trị", "Bấm Lưu"],
                data="Đơn vị đang hoạt động",
                expected="Lưu thành công",
                case_type="normal",
                priority="Cao",
            ),
            TestCase(
                code="TC-G1",
                group="G",
                title="Gửi đơn vị đang ngừng hoạt động",
                precondition="Mở màn sửa TH2",
                steps=["Mở devtools", "Sửa payload", "Gửi"],
                data="Đơn vị Ngừng hoạt động",
                expected="Máy chủ từ chối",
                case_type="abnormal",
                priority="Cao",
            ),
        ],
    )
