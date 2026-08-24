"""UI-04 — lịch sử (SRS FR-8)."""

from __future__ import annotations

from fastapi import APIRouter, Request
from sqlalchemy import func, select

from app.deps import CurrentUser, DbSession, render
from app.models.generation_case import GenerationCase
from app.services import generation_service

router = APIRouter(tags=["history"])


@router.get("/history")
async def history_page(request: Request, session: DbSession, user: CurrentUser, q: str = ""):
    generations = await generation_service.list_history(session, user.id, query=q)
    counts: dict[int, int] = {}
    if generations:
        rows = await session.execute(
            select(GenerationCase.generation_id, func.count())
            .where(GenerationCase.generation_id.in_([g.id for g in generations]))
            .group_by(GenerationCase.generation_id)
        )
        counts = dict(rows.all())
    return render(
        request,
        "history/list.html",
        {
            "user": user,
            "active": "history",
            "generations": generations,
            "counts": counts,
            "query": q,
        },
    )
