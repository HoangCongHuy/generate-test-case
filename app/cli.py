"""Lệnh dòng lệnh vận hành: tạo quản trị, dọn dữ liệu định kỳ (SRS NFR-O6)."""

from __future__ import annotations

import argparse
import asyncio
import getpass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, select

from app.config import get_settings
from app.db import get_sessionmaker
from app.models.audit_log import AuditLog
from app.models.uploaded_file import UploadedFile
from app.services import auth_service, generation_service


async def create_admin(username: str | None, full_name: str | None) -> None:
    """SRS FR-1.7 — tài khoản quản trị đầu tiên tạo bằng dòng lệnh, không bằng migration."""
    username = username or input("Tên đăng nhập: ").strip()
    full_name = full_name or input("Họ tên: ").strip()
    password = getpass.getpass("Mật khẩu: ")
    if password != getpass.getpass("Nhập lại mật khẩu: "):
        raise SystemExit("Hai lần nhập mật khẩu không khớp.")

    async with get_sessionmaker()() as session:
        if await auth_service.find_by_username(session, username):
            raise SystemExit(f"Tài khoản '{username}' đã tồn tại.")
        await auth_service.create_user(
            session,
            username=username,
            full_name=full_name,
            password=password,
            is_admin=True,
            must_change_password=False,
        )
        await session.commit()
    print(f"Đã tạo tài khoản quản trị '{username}'.")


async def purge_uploads() -> None:
    """FR-8.7 — xoá file quá hạn trên đĩa, **giữ bản ghi** để lịch sử còn biết đã có gì."""
    now = datetime.now(UTC)
    removed = 0
    async with get_sessionmaker()() as session:
        expired = list(
            (
                await session.scalars(
                    select(UploadedFile).where(
                        UploadedFile.expires_at < now, UploadedFile.purged_at.is_(None)
                    )
                )
            ).all()
        )
        for record in expired:
            Path(record.stored_path).unlink(missing_ok=True)
            record.purged_at = now
            removed += 1
        await session.commit()
    print(f"Đã dọn {removed} tệp quá hạn.")


async def purge_audit() -> None:
    settings = get_settings()
    cutoff = datetime.now(UTC) - timedelta(days=settings.audit_retention_days)
    async with get_sessionmaker()() as session:
        result = await session.execute(delete(AuditLog).where(AuditLog.created_at < cutoff))
        await session.commit()
    days = settings.audit_retention_days
    print(f"Đã xoá {result.rowcount or 0} bản ghi nhật ký cũ hơn {days} ngày.")


async def reap_stale() -> None:
    count = await generation_service.reap_stale(get_sessionmaker())
    print(f"Đã đánh dấu thất bại cho {count} lần sinh bị treo.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="Lệnh vận hành")
    sub = parser.add_subparsers(dest="command", required=True)

    admin_cmd = sub.add_parser("create-admin", help="Tạo tài khoản quản trị")
    admin_cmd.add_argument("--username")
    admin_cmd.add_argument("--full-name")

    sub.add_parser("purge-uploads", help="Xoá tệp đính kèm quá hạn giữ")
    sub.add_parser("purge-audit", help="Xoá nhật ký thao tác quá hạn giữ")
    sub.add_parser("reap-stale-generations", help="Đánh dấu thất bại cho lần sinh bị treo")

    args = parser.parse_args()
    if args.command == "create-admin":
        asyncio.run(create_admin(args.username, args.full_name))
    elif args.command == "purge-uploads":
        asyncio.run(purge_uploads())
    elif args.command == "purge-audit":
        asyncio.run(purge_audit())
    elif args.command == "reap-stale-generations":
        asyncio.run(reap_stale())


if __name__ == "__main__":
    main()
