"""Dựng structlog. Gọi **một lần duy nhất** ở `main.py` trước khi gắn router."""

from __future__ import annotations

import logging
import sys

import structlog

from app.config import Settings
from app.logging.processors import make_truncator, mask_secrets


def configure_logging(settings: Settings) -> None:
    if settings.log_file is not None:
        settings.log_file.parent.mkdir(parents=True, exist_ok=True)
        stream = settings.log_file.open("a", encoding="utf-8")
    else:
        stream = sys.stdout
    logging.basicConfig(format="%(message)s", stream=stream, level=settings.log_level.upper())
    renderer = (
        structlog.dev.ConsoleRenderer()
        if settings.log_format == "console"
        else structlog.processors.JSONRenderer(ensure_ascii=False)
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            mask_secrets,  # ⭐ phải đứng TRƯỚC renderer
            make_truncator(settings.log_max_field_chars),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            logging.getLevelName(settings.log_level.upper())
        ),
        logger_factory=structlog.PrintLoggerFactory(file=stream),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str = "app"):
    return structlog.get_logger(name)
