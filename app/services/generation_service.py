"""Điều phối một lần sinh: nạp tài liệu → prompt → gọi mô hình → lưu case (CODEBASE §3)."""

from __future__ import annotations

import asyncio
import hashlib
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import get_settings
from app.ingest import chunker
from app.ingest.router import ReadResult
from app.logging.setup import get_logger
from app.models.generation import STYLE_PROFILES, Generation
from app.models.generation_context import GenerationContext
from app.models.generation_share import GenerationShare
from app.models.uploaded_file import UploadedFile
from app.models.user import User
from app.prompt import builder
from app.providers import json_coercion, registry
from app.providers.base import (
    GenerateRequest,
    ImageBlock,
    LLMError,
    ModelCapabilities,
    TokenUsage,
)
from app.providers.url_guard import UrlBlocked
from app.schemas.case import GROUP_NAMES, CaseSet, SkippedGroup, caseset_json_schema
from app.services import case_service, context_service, credential_service, host_service

log = get_logger("generation")

TRANSIENT_TRIES = 2
TRANSIENT_BACKOFF_S = 3.0

MAX_DOC_CHARS = 120_000


@dataclass(slots=True)
class GenerationInput:
    screen_name: str
    ticket: str | None
    context_preset_ids: list[int]
    credential_id: int
    groups: list[str]
    model: str | None
    extra_note: str | None
    document_text: str
    read_result: ReadResult | None = None
    style_profile: str = "default"


class GenerationRefused(ValueError):
    """Từ chối trước khi gọi mô hình — thiếu cấu hình hoặc đầu vào rỗng."""


async def create(session: AsyncSession, user: User, data: GenerationInput) -> Generation:
    if not data.document_text.strip():
        raise GenerationRefused(
            "Chưa có tài liệu nghiệp vụ. Dán nội dung hoặc đính kèm tệp trước khi sinh."
        )

    groups = [g for g in sorted(GROUP_NAMES) if g in set(data.groups)]
    if not groups:
        raise GenerationRefused(
            "Chưa chọn nhóm testcase nào. Chọn ít nhất một nhóm A–H trước khi sinh."
        )

    style = data.style_profile if data.style_profile in STYLE_PROFILES else "default"

    credential = await credential_service.get_owned(session, data.credential_id, user.id)
    if credential is None:
        raise GenerationRefused("Bộ kết nối không tồn tại hoặc không thuộc về bạn.")

    taxonomy = await context_service.current_taxonomy(session)
    versions = await context_service.current_versions(session, data.context_preset_ids)

    fitted = chunker.fit(data.document_text, MAX_DOC_CHARS)
    profile = credential.profile
    model = registry.resolve_model(profile, credential, data.model)

    generation = Generation(
        user_id=user.id,
        screen_name=data.screen_name.strip(),
        ticket=(data.ticket or "").strip() or None,
        status="pending",
        # Cột đơn giữ bộ đầu tiên cho dữ liệu cũ và cho truy vấn nhanh; danh sách đầy đủ
        # nằm ở bảng nối generation_context.
        context_preset_version_id=versions[0].id if versions else None,
        taxonomy_version_id=taxonomy.id if taxonomy else None,
        extra_note=(data.extra_note or "").strip() or None,
        provider_profile_id=profile.id,
        api_credential_id=credential.id,
        provider_snapshot={
            "profile_name": profile.name,
            "kind": profile.kind,
            "model": model,
            "endpoint_host": _host_of(profile.endpoint_url or credential.base_url or ""),
        },
        model=model,
        requested_groups=groups,
        style_profile=style,
        input_text=fitted.text,
        input_chars=len(fitted.text),
        is_summarized=fitted.was_truncated,
    )
    session.add(generation)
    await session.flush()

    for index, version in enumerate(versions, start=1):
        session.add(
            GenerationContext(
                generation_id=generation.id,
                context_preset_version_id=version.id,
                seq=index,
            )
        )
    await session.flush()

    if data.read_result:
        _record_files(session, generation, data.read_result)
        await session.flush()
    return generation


def _host_of(url: str) -> str:
    from urllib.parse import urlparse

    return urlparse(url).hostname or ""


def _record_files(session: AsyncSession, generation: Generation, result: ReadResult) -> None:
    settings = get_settings()
    expires = datetime.now(UTC) + timedelta(days=settings.upload_retention_days)
    for file in result.files:
        stored = settings.upload_dir / f"{generation.id}_{file.sha256[:16]}_{file.filename}"
        session.add(
            UploadedFile(
                generation_id=generation.id,
                kind=file.kind,
                original_name=file.filename,
                stored_path=str(stored),
                mime=file.mime,
                size_bytes=file.size_bytes,
                sha256=file.sha256,
                extracted_chars=file.extracted_chars or None,
                expires_at=expires,
            )
        )


async def run(
    sessionmaker: async_sessionmaker[AsyncSession],
    generation_id: int,
    images: list[ImageBlock] | None = None,
) -> None:
    """Chạy nền. Mọi lỗi đều phải hạ cánh vào `status = failed`, không được nuốt."""
    images = images or []
    async with sessionmaker() as session:
        generation = await session.get(Generation, generation_id)
        if generation is None:
            return
        generation.status = "running"
        generation.started_at = datetime.now(UTC)
        await session.commit()

    started = time.perf_counter()
    try:
        async with sessionmaker() as session:
            await _do_generate(session, generation_id, images, started)
            await session.commit()
    except Exception as exc:  # noqa: BLE001 - tác vụ nền: mọi lỗi phải được ghi lại
        async with sessionmaker() as session:
            generation = await session.get(Generation, generation_id)
            if generation is None:
                return
            friendly = getattr(exc, "friendly", None) or "Sinh testcase thất bại."
            raw = getattr(exc, "raw", "") or str(exc)
            generation.status = "failed"
            generation.error_class = type(exc).__name__
            generation.error_message = f"{friendly}\n\n{raw}"[:8000]
            generation.finished_at = datetime.now(UTC)
            generation.duration_ms = int((time.perf_counter() - started) * 1000)
            await session.commit()
        log.error(
            "generation.failed",
            generation_id=generation_id,
            error_class=type(exc).__name__,
            message=str(exc),
        )


async def _do_generate(
    session: AsyncSession, generation_id: int, images: list[ImageBlock], started: float
) -> None:
    generation = await session.get(Generation, generation_id)
    if generation is None:
        return

    prompt = await build_prompt(session, generation, image_count=len(images))
    provider, capabilities, runtime = await _build_provider(session, generation)

    log.info(
        "generation.started",
        generation_id=generation.id,
        user_id=generation.user_id,
        profile_kind=generation.provider_snapshot.get("kind"),
        model=generation.model,
        input_chars=generation.input_chars,
        image_count=len(images),
    )

    batch_error: LLMError | None = None
    if runtime.groups_per_call:
        case_set, usage, attempts, batch_error = await _generate_by_batches(
            session, generation, provider, prompt, capabilities, images, runtime
        )
    else:
        wanted = _requested_groups(generation)
        scoped = prompt
        if len(wanted) < len(GROUP_NAMES):
            scoped = builder.build_group_batch(
                base=prompt,
                groups=[(g, GROUP_NAMES[g]) for g in wanted],
                existing_codes=[],
            )
        request = _build_request(scoped, capabilities, images, runtime.max_tokens)
        case_set, usage, attempts = await _call_with_retry(provider, request, generation)
        # Mô hình hay sinh lấn sang nhóm không được xin
        case_set.cases = [c for c in case_set.cases if c.group in wanted]
        case_set.renumber(generation.style_profile)
        await case_service.replace_all(session, generation, case_set)

    if generation.style_profile == "vlxp":
        generation.case_prefix = case_set.case_prefix or "TC_"
        # Nhánh lô đánh mã theo từng lô; chuẩn hoá lại tuần tự trên toàn bộ dòng đã lưu.
        await case_service.renumber(session, generation.id)
        case_set.renumber("vlxp")

    generation.original_caseset_json = case_set.model_dump(mode="json")
    generation.general_preconditions = list(case_set.general_preconditions)
    generation.skipped_groups = [s.model_dump() for s in case_set.skipped_groups]
    generation.error_messages = [e.model_dump() for e in case_set.error_messages]
    generation.token_in = usage.token_in
    generation.token_out = usage.token_out
    generation.attempt_count = attempts
    hong_sach = batch_error is not None and not case_set.cases
    generation.status = "failed" if hong_sach else "done"
    generation.finished_at = datetime.now(UTC)
    generation.duration_ms = int((time.perf_counter() - started) * 1000)

    if hong_sach:
        # Hỏng sạch mọi lô. Ghi phần đã biết — nhất là lý do của từng nhóm — rồi mới ném lên,
        # vì `run()` mở phiên khác để đánh dấu thất bại, phiên này không commit là mất trắng.
        await session.commit()
        raise batch_error

    log.info(
        "generation.finished",
        generation_id=generation.id,
        case_count=len(case_set.cases),
        groups_covered="".join(sorted(case_set.covered_groups())),
        duration_ms=generation.duration_ms,
    )


async def build_prompt(
    session: AsyncSession, generation: Generation, *, image_count: int = 0
) -> builder.BuiltPrompt:
    taxonomy_md = (
        builder.SEED_TAXONOMY_VLXP
        if generation.style_profile == "vlxp"
        else builder.SEED_TAXONOMY
    )
    if generation.taxonomy_version_id:
        from app.models.taxonomy_version import TaxonomyVersion

        version = await session.get(TaxonomyVersion, generation.taxonomy_version_id)
        if version:
            taxonomy_md = version.content_md

    contexts = await context_service.versions_for_generation(session, generation.id)
    if not contexts and generation.context_preset_version_id:
        # Lần sinh cũ tạo trước khi có bảng nối
        from app.models.context_preset import ContextPresetVersion

        version = await session.get(ContextPresetVersion, generation.context_preset_version_id)
        if version:
            contexts = [version]

    context_blocks = [(v.preset.name, v.content_md) for v in contexts]

    return builder.build(
        taxonomy_md=taxonomy_md,
        context_md=context_blocks,
        document_text=generation.input_text or "",
        screen_name=generation.screen_name,
        ticket=generation.ticket,
        extra_note=generation.extra_note,
        image_count=image_count,
        style_profile=generation.style_profile,
    )


async def _build_provider(session: AsyncSession, generation: Generation):
    from app.models.api_credential import ApiCredential
    from app.models.provider_profile import ProviderProfile

    profile = await session.get(ProviderProfile, generation.provider_profile_id or 0)
    credential = (
        await session.get(ApiCredential, generation.api_credential_id)
        if generation.api_credential_id
        else None
    )
    if profile is None:
        raise LLMError("Hồ sơ mô hình đã bị xoá, không sinh lại được.")

    rules = await host_service.rules(session)
    try:
        provider = registry.build(profile, credential, model=generation.model, host_rules=rules)
    except UrlBlocked as exc:
        raise LLMError(str(exc), kind="url_blocked") from exc
    except registry.ProviderConfigError as exc:
        raise LLMError(str(exc), kind="config") from exc
    return (
        provider,
        provider.capabilities,
        _ProfileRuntime(profile.max_tokens, profile.groups_per_call),
    )


@dataclass(slots=True)
class _ProfileRuntime:
    """Hai thiết lập của hồ sơ mà tầng gọi mô hình cần biết."""

    max_tokens: int
    groups_per_call: int


def _requested_groups(generation: Generation) -> list[str]:
    """Nhóm người dùng đã chọn ở màn sinh; lần sinh cũ không có thì coi như cả tám."""
    chosen = {str(g) for g in (generation.requested_groups or [])}
    return [g for g in sorted(GROUP_NAMES) if g in chosen] or sorted(GROUP_NAMES)


def _group_batches(size: int, groups: list[str]) -> list[list[tuple[str, str]]]:
    named = [(g, GROUP_NAMES[g]) for g in groups]
    return [named[i : i + size] for i in range(0, len(named), size)]


async def _generate_by_batches(
    session: AsyncSession,
    generation: Generation,
    provider,
    prompt: builder.BuiltPrompt,
    capabilities: ModelCapabilities,
    images: list[ImageBlock],
    runtime: _ProfileRuntime,
):
    """Sinh từng lô nhóm, ghi xuống CSDL ngay sau mỗi lô (FR-5.10).

    Ghi ngay chứ không gom tới cuối: lô sau hỏng thì các nhóm đã sinh vẫn còn, và trang kết
    quả đang hỏi lại mỗi 2 giây sẽ đếm được case tăng dần thay vì nhìn spinner suốt.
    """
    merged = CaseSet(screen_name=generation.screen_name, ticket=generation.ticket)
    token_in = token_out = 0
    attempts = 0
    last_error: LLMError | None = None

    for batch in _group_batches(runtime.groups_per_call, _requested_groups(generation)):
        wanted = {group for group, _ in batch}
        sub = builder.build_group_batch(
            base=prompt, groups=batch, existing_codes=[c.code for c in merged.cases]
        )
        request = _build_request(sub, capabilities, images, runtime.max_tokens)
        try:
            case_set, usage, tries = await _call_with_retry(provider, request, generation)
        except LLMError as exc:
            # Một lô hỏng không được kéo theo những nhóm đã sinh xong
            log.warning(
                "generation.batch_failed",
                groups="".join(sorted(wanted)),
                error_kind=exc.kind,
                message=exc.friendly,
            )
            last_error = exc
            merged.skipped_groups.extend(
                SkippedGroup(group=group, reason=f"Lỗi khi sinh: {exc.friendly}")
                for group in sorted(wanted)
            )
            continue

        attempts += tries
        token_in += usage.token_in or 0
        token_out += usage.token_out or 0

        # Mô hình hay trả lấn sang nhóm khác — chỉ nhận đúng nhóm đã xin
        added = [c for c in case_set.cases if c.group in wanted]
        merged.cases.extend(added)
        if case_set.case_prefix and case_set.case_prefix != "TC-":
            merged.case_prefix = case_set.case_prefix
        merged.skipped_groups.extend(s for s in case_set.skipped_groups if s.group in wanted)
        for pre in case_set.general_preconditions:
            if pre not in merged.general_preconditions:
                merged.general_preconditions.append(pre)
        for err in case_set.error_messages:
            if all((err.field, err.message) != (e.field, e.message) for e in merged.error_messages):
                merged.error_messages.append(err)

        await case_service.append_cases(session, generation, added)
        await session.commit()
        log.info(
            "generation.batch_done",
            generation_id=generation.id,
            groups="".join(sorted(wanted)),
            case_count=len(added),
        )

    return merged, TokenUsage(token_in, token_out), max(attempts, 1), last_error


def _build_request(
    prompt: builder.BuiltPrompt,
    capabilities: ModelCapabilities,
    images: list[ImageBlock],
    max_tokens: int = 16000,
) -> GenerateRequest:
    """Hồ sơ không ép được JSON thì lược đồ phải đi bằng đường prompt (FR-10.6).

    `system.md` bảo mô hình trả về "đúng lược đồ được cung cấp"; hồ sơ có `response_format`
    hay tool thì lược đồ đi kênh đó, còn hồ sơ dự phòng mà không chèn vào prompt thì mô
    hình không hề thấy lược đồ nào và trả về văn xuôi.
    """
    schema = caseset_json_schema()
    user = prompt.user
    if not capabilities.supports_json_schema:
        user += "\n\n---\n\n" + builder.json_only_instruction(schema)
    return GenerateRequest(
        system=prompt.system,
        user=user,
        json_schema=schema,
        images=images if capabilities.supports_vision else [],
        max_tokens=max_tokens,
    )


def _with_instruction(request: GenerateRequest, instruction: str) -> GenerateRequest:
    """Giữ nguyên mọi thứ, chỉ nối thêm chỉ dẫn sửa lỗi cho lần thử lại."""
    return GenerateRequest(
        system=request.system,
        user=request.user + "\n\n" + instruction,
        json_schema=request.json_schema,
        images=request.images,
        max_tokens=request.max_tokens,
        temperature=request.temperature,
    )


async def _generate_once(provider, request: GenerateRequest):
    """Thử lại khi lỗi thuộc về đường truyền, không thuộc về prompt.

    5xx và đứt mạng không phải lỗi của nội dung gửi đi, nên không được tiêu mất lượt thử
    lại dành cho JSON sai lược đồ (FR-5.3) — đó là lý do vòng này nằm tách khỏi vòng kia.
    `httpx` được bắt ở đây vì không nhà cung cấp nào gói lỗi mạng lại: để nguyên thì người
    dùng chỉ thấy "Sinh testcase thất bại." kèm tên lớp ngoại lệ tiếng Anh.
    """
    for try_no in range(1, TRANSIENT_TRIES + 1):
        try:
            return await provider.generate(request)
        except httpx.HTTPError as exc:
            last = LLMError(f"Không gọi được nhà cung cấp: {exc}", raw=repr(exc), kind="network")
        except LLMError as exc:
            if not exc.http_status or exc.http_status < 500:
                raise
            last = exc
        if try_no >= TRANSIENT_TRIES:
            raise last
        log.warning(
            "generation.transient_retry",
            try_no=try_no,
            kind=last.kind,
            http_status=last.http_status,
        )
        await asyncio.sleep(TRANSIENT_BACKOFF_S)
    raise AssertionError("không tới được")  # pragma: no cover


async def _call_with_retry(provider, request: GenerateRequest, generation: Generation):
    """Gọi mô hình; JSON sai lược đồ thì thử lại **đúng một lần** (SRS FR-5.3)."""
    attempt = 0
    last_raw = ""
    current = request

    while attempt < 2:
        attempt += 1
        call_started = time.perf_counter()
        try:
            payload, usage = await _generate_once(provider, current)
        except LLMError as exc:
            if exc.kind not in ("text_payload", "not_json"):
                raise
            # Hồ sơ không ép được JSON → chế độ dự phòng (FR-10.6)
            try:
                payload, usage = json_coercion.extract_json(exc.raw), _empty_usage()
            except ValueError as coerce_exc:
                log.warning("generation.no_json_block", attempt=attempt)
                if attempt >= 2:
                    raise LLMError(
                        f"{coerce_exc} Nguyên văn phản hồi của mô hình ở bên dưới.",
                        raw=exc.raw,
                        kind="not_json",
                    ) from coerce_exc
                current = _with_instruction(current, json_coercion.json_only_reminder())
                continue

        log.info(
            "generation.llm_call",
            provider_kind=generation.provider_snapshot.get("kind"),
            model=generation.model,
            duration_ms=int((time.perf_counter() - call_started) * 1000),
            token_in=usage.token_in,
            token_out=usage.token_out,
            attempt=attempt,
        )

        try:
            case_set = json_coercion.validate_caseset(payload)
        except ValidationError as exc:
            detail = json_coercion.describe_validation_error(exc)
            log.warning(
                "generation.schema_invalid",
                attempt=attempt,
                error_path=detail.splitlines()[0] if detail else "",
            )
            last_raw = str(payload)[:6000]
            if attempt >= 2:
                from app.providers.base import SchemaValidationError

                raise SchemaValidationError(
                    "Mô hình trả về dữ liệu không đúng cấu trúc sau 2 lần thử. "
                    "Xem JSON thô bên dưới để không mất công.",
                    raw=last_raw,
                    error_path=detail,
                ) from exc
            current = _with_instruction(current, json_coercion.retry_instruction(detail))
            continue

        if not case_set.screen_name:
            case_set.screen_name = generation.screen_name
        if generation.ticket and not case_set.ticket:
            case_set.ticket = generation.ticket
        case_set.renumber(generation.style_profile)
        return case_set, usage, attempt

    raise LLMError("Không lấy được kết quả hợp lệ từ mô hình.")


def _empty_usage() -> TokenUsage:
    return TokenUsage()


# --- Lịch sử ---------------------------------------------------------------


async def list_history(
    session: AsyncSession, user_id: int, *, query: str = "", limit: int = 50
) -> list[Generation]:
    shared = select(GenerationShare.generation_id).where(
        GenerationShare.shared_with_user_id == user_id
    )
    stmt = (
        select(Generation)
        .where(or_(Generation.user_id == user_id, Generation.id.in_(shared)))
        .order_by(Generation.created_at.desc())
        .limit(limit)
    )
    if query.strip():
        pattern = f"%{query.strip()}%"
        stmt = stmt.where(
            or_(Generation.screen_name.ilike(pattern), Generation.ticket.ilike(pattern))
        )
    return list((await session.scalars(stmt)).all())


async def get_readable(
    session: AsyncSession, generation_id: int, user_id: int
) -> tuple[Generation | None, bool]:
    """Trả về (lần sinh, có quyền sửa không). Kiểm tra quyền ở tầng server (NFR-S8)."""
    generation = await session.get(Generation, generation_id)
    if generation is None:
        return None, False
    if generation.user_id == user_id:
        return generation, True
    shared = await session.scalar(
        select(GenerationShare).where(
            GenerationShare.generation_id == generation_id,
            GenerationShare.shared_with_user_id == user_id,
        )
    )
    if shared is not None:
        return generation, False  # chế độ chỉ đọc UI-03b
    return None, False


async def count_for_user(session: AsyncSession, user_id: int) -> int:
    return (
        await session.scalar(
            select(func.count()).select_from(Generation).where(Generation.user_id == user_id)
        )
    ) or 0


async def reap_stale(sessionmaker: async_sessionmaker[AsyncSession]) -> int:
    """FR-8.8 — lần sinh treo quá lâu thì đánh dấu thất bại."""
    settings = get_settings()
    cutoff = datetime.now(UTC) - timedelta(minutes=settings.stale_generation_minutes)
    async with sessionmaker() as session:
        stale = list(
            (
                await session.scalars(
                    select(Generation).where(
                        Generation.status.in_(("pending", "running")),
                        Generation.created_at < cutoff,
                    )
                )
            ).all()
        )
        for generation in stale:
            generation.status = "failed"
            generation.error_class = "StaleGeneration"
            generation.error_message = (
                "Lần sinh bị treo quá lâu và đã được đánh dấu thất bại. "
                "Tiến trình xử lý có thể đã bị dừng giữa chừng. Hãy sinh lại."
            )
            generation.finished_at = datetime.now(UTC)
        await session.commit()
        return len(stale)


def content_digest(text: str) -> str:
    """Băm ngắn để tham chiếu tài liệu trong log mà không ghi nội dung (CODEBASE §7.2)."""
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def stored_file_path(settings_upload_dir: Path, generation_id: int, sha: str, name: str) -> Path:
    return settings_upload_dir / f"{generation_id}_{sha[:16]}_{name}"


async def regenerate_group(
    sessionmaker: async_sessionmaker[AsyncSession], generation_id: int, group: str
) -> int:
    """FR-5.10 — sinh thêm case cho **một nhóm**, giữ nguyên các case đang có.

    Trả về số case thêm được. Lỗi được ném lên để tầng web hiển thị nguyên văn.
    """
    from app.schemas.case import GROUP_NAMES

    async with sessionmaker() as session:
        generation = await session.get(Generation, generation_id)
        if generation is None:
            raise GenerationRefused("Không tìm thấy lần sinh này.")

        existing = await case_service.list_cases(session, generation_id)
        base = await build_prompt(session, generation)
        prompt = builder.build_group_supplement(
            base=base,
            group=group,
            group_name=GROUP_NAMES.get(group, ""),
            existing_codes=[c.case_code for c in existing],
        )
        provider, capabilities, runtime = await _build_provider(session, generation)

        request = _build_request(prompt, capabilities, [], runtime.max_tokens)
        case_set, usage, _ = await _call_with_retry(provider, request, generation)

        wanted = [c for c in case_set.cases if c.group == group]
        added = await case_service.append_cases(session, generation, wanted)
        generation.token_in = (generation.token_in or 0) + (usage.token_in or 0)
        generation.token_out = (generation.token_out or 0) + (usage.token_out or 0)
        await session.commit()

    log.info(
        "generation.group_supplemented",
        generation_id=generation_id,
        group=group,
        case_count=len(added),
    )
    return len(added)
