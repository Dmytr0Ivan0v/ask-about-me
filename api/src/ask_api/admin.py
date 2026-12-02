"""admin: the owner's view of the journal and the spending, under /admin/api behind Cloudflare Access."""

from datetime import UTC, date, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict

from ask_api import access, journal, limits, sessions, stats


async def signed_in(request: Request) -> None:
    # Access lets only the owner through to /admin; the signed token shows the request came that way
    res = request.app.state.res
    token = request.headers.get('cf-access-jwt-assertion')
    if not token:
        raise HTTPException(401, 'no_token')
    try:
        await access.claims(res.access, res.http, token)
    except jwt.InvalidTokenError:
        raise HTTPException(403, 'bad_token') from None


router = APIRouter(prefix='/admin/api', dependencies=[Depends(signed_in)])


class Entry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asked_at: datetime
    session: str
    lang: str
    question: str
    search_query: str | None
    answer: str
    top_score: float | None
    verdict: str
    input_tokens: int
    output_tokens: int
    cost_usd: float


class Page(BaseModel):
    entries: list[Entry]
    next: int | None             # 'before' for the next page; None on the last one


class DayTotals(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    day: date
    questions: int
    sessions: int
    verdicts: dict[str, int]
    cost_usd: float


class Now(BaseModel):
    spent_today: float
    daily_budget: float
    spent_month: float
    monthly_limit: float
    open_sessions: int
    closed_sessions: int


class Stats(BaseModel):
    days: list[DayTotals]
    scores: list[tuple[float, int]]     # (top score rounded down to 0.01, questions)
    now: Now


@router.get('/stats')
async def overview(request: Request, days: Annotated[int, Query(ge=1, le=366)] = 30) -> Stats:
    res = request.app.state.res
    today = datetime.now(UTC).date()
    since, month = today - timedelta(days=days - 1), today.replace(day=1)
    totals, asked = await stats.overview(res.journal, min(since, month))
    open_, closed = await sessions.census(res.redis, res.config.limits.guard_strikes)
    return Stats(
        days=[DayTotals.model_validate(d) for d in totals if d.day >= since],
        scores=stats.scores([q for q in asked if q.asked_at >= journal.midnight(since)]),
        now=Now(
            spent_today=await limits.spent_today(res.redis),
            daily_budget=res.config.limits.daily_budget_usd,
            spent_month=round(sum(d.cost_usd for d in totals if d.day >= month), 6),
            monthly_limit=res.config.monthly_limit_usd,
            open_sessions=open_,
            closed_sessions=closed,
        ),
    )


@router.get('/questions')
async def questions(request: Request,
                    verdict: Annotated[list[str] | None, Query()] = None,
                    lang: str | None = None,
                    text: str | None = None,
                    since: date | None = None,
                    until: date | None = None,
                    before: int | None = None,
                    limit: Annotated[int, Query(ge=1, le=200)] = 50) -> Page:
    found = await journal.page(request.app.state.res.journal, verdicts=verdict or [], lang=lang, text=text,
                               since=since, until=until, before=before, limit=limit)
    return Page(entries=[Entry.model_validate(q) for q in found],
                next=found[-1].id if len(found) == limit else None)


@router.get('/sessions/{key}')
async def conversation(request: Request, key: str) -> list[Entry]:
    return [Entry.model_validate(q) for q in await journal.conversation(request.app.state.res.journal, key)]


@router.delete('/questions/{question_id}', status_code=204)
async def remove(request: Request, question_id: int) -> Response:
    # for a question where the visitor left something personal
    if not await journal.remove(request.app.state.res.journal, question_id):
        raise HTTPException(404, 'not_found')
    return Response(status_code=204)
