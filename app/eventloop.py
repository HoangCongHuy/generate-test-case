"""Vòng lặp sự kiện tương thích psycopg.

Windows mặc định dùng `ProactorEventLoop`, nhưng psycopg bất đồng bộ **từ chối** vòng lặp đó
(`psycopg.InterfaceError`). Mọi điểm vào tự tạo vòng lặp — `app.cli`, uvicorn, pytest — phải đi
qua đây, nếu không lệnh đầu tiên chạm CSDL sẽ hỏng.

Trên Linux (môi trường triển khai thật) module này trả về đúng vòng lặp mặc định.
"""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Coroutine
from typing import Any


def new_event_loop() -> asyncio.AbstractEventLoop:
    """Cũng là loop factory cho uvicorn: `--loop app.eventloop:new_event_loop`."""
    if sys.platform == "win32":
        return asyncio.SelectorEventLoop()
    return asyncio.new_event_loop()


def run[T](coro: Coroutine[Any, Any, T]) -> T:
    """Thay cho `asyncio.run` ở mọi điểm vào đồng bộ."""
    return asyncio.run(coro, loop_factory=new_event_loop)
