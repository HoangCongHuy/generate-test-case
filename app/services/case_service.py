"""Sửa/thêm/xoá case, đánh lại mã, kiểm tra nhóm thiếu (SRS FR-6)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.generation import Generation
from app.models.generation_case import GenerationCase
from app.schemas.case import (
    GROUP_NAMES,
    REQUIRED_GROUPS,
    CaseSet,
    ErrorMessage,
    SkippedGroup,
    TestCase,
)

EDITABLE_FIELDS = (
    "title",
    "precondition",
    "data",
    "expected",
    "case_type",
    "priority",
    "group_code",
)


async def list_cases(session: AsyncSession, generation_id: int) -> list[GenerationCase]:
    return list(
        (
            await session.scalars(
                select(GenerationCase)
                .where(GenerationCase.generation_id == generation_id)
                .order_by(GenerationCase.seq)
            )
        ).all()
    )


async def get_case(session: AsyncSession, case_id: int) -> GenerationCase | None:
    return await session.get(GenerationCase, case_id)


def group_counts(cases: list[GenerationCase]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for case in cases:
        counts[case.group_code] = counts.get(case.group_code, 0) + 1
    return counts


def missing_required(cases: list[GenerationCase], requested: list[str] | None = None) -> list[str]:
    """Nhóm bắt buộc không có case nào → dải cảnh báo đỏ (SRS FR-6.9).

    Nhóm người dùng cố tình không chọn ở màn sinh thì không phải là thiếu sót (FR-5.12).
    """
    counts = group_counts(cases)
    wanted = {str(g) for g in requested} if requested else set(REQUIRED_GROUPS)
    return [g for g in REQUIRED_GROUPS if g in wanted and not counts.get(g)]


async def replace_all(
    session: AsyncSession, generation: Generation, case_set: CaseSet
) -> list[GenerationCase]:
    """Ghi đè toàn bộ case của một lần sinh bằng bản mô hình vừa trả về."""
    for existing in await list_cases(session, generation.id):
        await session.delete(existing)
    await session.flush()

    rows: list[GenerationCase] = []
    for index, case in enumerate(case_set.cases, start=1):
        row = GenerationCase(
            generation_id=generation.id,
            seq=index,
            case_code=case.code,
            group_code=case.group,
            group_name=case.group_name or GROUP_NAMES.get(case.group, ""),
            title=case.title,
            precondition=case.precondition,
            steps=list(case.steps),
            data=case.data,
            expected=case.expected,
            case_type=case.case_type,
            priority=case.priority,
            section=case.section,
        )
        session.add(row)
        rows.append(row)
    await session.flush()
    return rows


async def append_cases(
    session: AsyncSession, generation: Generation, cases: list[TestCase]
) -> list[GenerationCase]:
    """FR-5.10 — thêm case của một nhóm, giữ nguyên case đang có."""
    existing = await list_cases(session, generation.id)
    used_codes = {c.case_code for c in existing}
    next_seq = max((c.seq for c in existing), default=0) + 1

    added: list[GenerationCase] = []
    for case in cases:
        # Mô hình hay đánh mã lại từ đầu khi sinh bổ sung — tự dịch sang mã còn trống
        in_group = len([c for c in existing if c.group_code == case.group])
        code = case.code
        suffix = 1
        while code in used_codes:
            suffix += 1
            code = f"TC-{case.group}{in_group + suffix}"
        used_codes.add(code)
        row = GenerationCase(
            generation_id=generation.id,
            seq=next_seq,
            case_code=code,
            group_code=case.group,
            group_name=case.group_name or GROUP_NAMES.get(case.group, ""),
            title=case.title,
            precondition=case.precondition,
            steps=list(case.steps),
            data=case.data,
            expected=case.expected,
            case_type=case.case_type,
            priority=case.priority,
            section=case.section,
        )
        session.add(row)
        added.append(row)
        next_seq += 1
    await session.flush()
    return added


async def update_field(
    session: AsyncSession, case: GenerationCase, field: str, value: str
) -> GenerationCase:
    if field == "steps":
        case.steps = [line.strip() for line in value.splitlines() if line.strip()]
    elif field in EDITABLE_FIELDS:
        setattr(case, field, value)
    else:
        raise ValueError(f"Không sửa được trường '{field}'.")
    case.is_edited = True
    await session.flush()
    return case


async def add_blank(
    session: AsyncSession, generation: Generation, group_code: str
) -> GenerationCase:
    existing = await list_cases(session, generation.id)
    in_group = [c for c in existing if c.group_code == group_code]
    row = GenerationCase(
        generation_id=generation.id,
        seq=max((c.seq for c in existing), default=0) + 1,
        case_code=f"TC-{group_code}{len(in_group) + 1}",
        group_code=group_code,
        group_name=GROUP_NAMES.get(group_code, ""),
        title="(case mới — nhập mô tả)",
        precondition="",
        steps=[],
        data="",
        expected="",
        case_type="normal",
        priority="Trung bình",
        is_user_added=True,
        is_edited=True,
    )
    session.add(row)
    await session.flush()
    return row


async def duplicate(session: AsyncSession, case: GenerationCase) -> GenerationCase:
    existing = await list_cases(session, case.generation_id)
    in_group = [c for c in existing if c.group_code == case.group_code]
    row = GenerationCase(
        generation_id=case.generation_id,
        seq=max((c.seq for c in existing), default=0) + 1,
        case_code=f"TC-{case.group_code}{len(in_group) + 1}",
        group_code=case.group_code,
        group_name=case.group_name,
        title=f"{case.title} (bản sao)",
        precondition=case.precondition,
        steps=list(case.steps),
        data=case.data,
        expected=case.expected,
        case_type=case.case_type,
        priority=case.priority,
        section=case.section,
        is_user_added=True,
        is_edited=True,
    )
    session.add(row)
    await session.flush()
    return row


async def reorder(session: AsyncSession, generation_id: int, ordered_ids: list[int]) -> None:
    """Hoán vị `seq` trong một giao dịch — ràng buộc duy nhất hoãn cho phép (DATABASE §3.9)."""
    cases = {c.id: c for c in await list_cases(session, generation_id)}
    for index, case_id in enumerate(ordered_ids, start=1):
        case = cases.get(case_id)
        if case is not None:
            case.seq = index
    await session.flush()
    await renumber(session, generation_id)


async def renumber(session: AsyncSession, generation_id: int) -> None:
    """Đánh lại mã case, giữ thứ tự hiện tại (SRS FR-6.5).

    default: theo nhóm A–H → TC-<nhóm><n>. vlxp: tuần tự toàn bộ → <case_prefix><n>.
    """
    generation = await session.get(Generation, generation_id)
    cases = await list_cases(session, generation_id)
    if generation is not None and generation.style_profile == "vlxp":
        prefix = generation.case_prefix or "TC_"
        for index, case in enumerate(cases, start=1):
            case.case_code = f"{prefix}{index}"
        await session.flush()
        return
    counters: dict[str, int] = {}
    for case in cases:
        counters[case.group_code] = counters.get(case.group_code, 0) + 1
        case.case_code = f"TC-{case.group_code}{counters[case.group_code]}"
    await session.flush()


def to_case_set(generation: Generation, cases: list[GenerationCase]) -> CaseSet:
    """Dựng `CaseSet` từ **bản đã sửa trên lưới** — đây mới là bản đem xuất (FR-7.1)."""
    return CaseSet(
        screen_name=generation.screen_name,
        ticket=generation.ticket,
        case_prefix=generation.case_prefix or "TC_",
        general_preconditions=list(generation.general_preconditions or []),
        skipped_groups=[SkippedGroup(**s) for s in (generation.skipped_groups or [])],
        error_messages=[ErrorMessage(**e) for e in (generation.error_messages or [])],
        cases=[
            TestCase(
                code=c.case_code,
                group=c.group_code,  # type: ignore[arg-type]
                group_name=c.group_name,
                title=c.title,
                precondition=c.precondition,
                steps=list(c.steps or []),
                data=c.data or "",
                expected=c.expected,
                case_type=c.case_type,  # type: ignore[arg-type]
                priority=c.priority,  # type: ignore[arg-type]
                section=c.section,
            )
            for c in cases
        ],
    )
