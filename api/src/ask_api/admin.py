"""admin: the journal, the spending and the knowledge base for the owner, under /admin/api behind Cloudflare Access."""

import io
import zipfile
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints
from starlette.concurrency import run_in_threadpool

from ask_api import access, index, journal, knowledge, limits, retrieval, sessions, stats
from ask_api.reply import Outcome, remembered, reply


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
    gap: str | None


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
    open_gaps: int


class Stats(BaseModel):
    days: list[DayTotals]
    scores: list[tuple[float, int]]     # (top score rounded down to 0.01, questions)
    now: Now


@router.get('/stats')
async def overview(request: Request, days: Annotated[int, Query(ge=1, le=366)] = 30) -> Stats:
    res = request.app.state.res
    today = datetime.now(UTC).date()
    since, month = today - timedelta(days=days - 1), today.replace(day=1)
    totals, asked = await stats.overview(res.db, min(since, month))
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
            open_gaps=await journal.open_gaps(res.db),
        ),
    )


@router.get('/questions')
async def questions(request: Request,
                    verdict: Annotated[list[str] | None, Query()] = None,
                    gap: Literal['open', 'closed'] | None = None,
                    lang: str | None = None,
                    text: str | None = None,
                    since: date | None = None,
                    until: date | None = None,
                    before: int | None = None,
                    limit: Annotated[int, Query(ge=1, le=200)] = 50) -> Page:
    found = await journal.page(request.app.state.res.db, verdicts=verdict or [], gap=gap, lang=lang, text=text,
                               since=since, until=until, before=before, limit=limit)
    return Page(entries=[Entry.model_validate(q) for q in found],
                next=found[-1].id if len(found) == limit else None)


@router.get('/sessions/{key}')
async def conversation(request: Request, key: str) -> list[Entry]:
    return [Entry.model_validate(q) for q in await journal.conversation(request.app.state.res.db, key)]


@router.delete('/questions/{question_id}', status_code=204)
async def remove(request: Request, question_id: int) -> Response:
    # for a question where the visitor left something personal
    if not await journal.remove(request.app.state.res.db, question_id):
        raise HTTPException(404, 'not_found')
    return Response(status_code=204)


@router.get('/questions/{question_id}')
async def question(request: Request, question_id: int) -> Entry:
    found = await journal.one(request.app.state.res.db, question_id)
    if not found:
        raise HTTPException(404, 'not_found')
    return Entry.model_validate(found)


class GapIn(BaseModel):
    gap: Literal['open', 'closed'] | None


@router.put('/questions/{question_id}/gap', status_code=204)
async def mark(request: Request, question_id: int, body: GapIn) -> Response:
    if not await journal.mark(request.app.state.res.db, question_id, body.gap):
        raise HTTPException(404, 'not_found')
    return Response(status_code=204)


class Retried(BaseModel):
    verdict: str
    answer: str
    search_query: str | None
    top_score: float | None
    cost_usd: float


@router.post('/questions/{question_id}/retry')
async def retry(request: Request, question_id: int) -> Retried:
    # the question again, as the site would answer it now; paid from the daily budget, not journaled
    res = request.app.state.res
    asked = await journal.one(res.db, question_id)
    if not asked:
        raise HTTPException(404, 'not_found')
    if await limits.spent_today(res.redis) >= res.config.limits.daily_budget_usd:
        raise HTTPException(503, 'budget')
    earlier = [q for q in await journal.conversation(res.db, asked.session)
               if q.id < asked.id and remembered(q.verdict)]
    history = [(q.question, q.answer) for q in earlier][-res.config.limits.history_pairs:]
    async for part in reply(res.openai, res.qdrant, res.encoder, res.config, asked.question, asked.lang, history):
        if isinstance(part, Outcome):
            outcome = part
    cost = outcome.cost(res.config.llm)
    await limits.charge(res.redis, cost)
    return Retried(verdict=outcome.verdict, answer=outcome.text, search_query=outcome.query,
                   top_score=outcome.top_score, cost_usd=round(cost, 6))


def one_line(value: str) -> str:
    if '\n' in value or value.startswith('#'):
        raise ValueError('one line, not starting with #')
    return value


def no_headings(value: str) -> str:
    # a '#' line would be a heading in the exported markdown and split the section
    if any(line.startswith('#') for line in value.splitlines()):
        raise ValueError('no lines starting with #')
    return value


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120), AfterValidator(one_line)]


class TopicIn(BaseModel):
    key: Annotated[str, StringConstraints(pattern=r'^[a-z0-9-]{1,40}$')]
    title: Title


class TitleIn(BaseModel):
    title: Title


class SectionIn(BaseModel):
    topic: str
    heading: Title
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000),
                    AfterValidator(no_headings)]


class SectionOut(BaseModel):
    id: int
    heading: str
    text: str
    pieces: int                  # lines it is searched by
    updated_at: datetime


class TopicOut(BaseModel):
    key: str
    title: str
    sections: list[SectionOut]


class VersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    section_id: int
    topic: str
    heading: str
    text: str
    deleted: bool
    saved_at: datetime


class SearchIn(BaseModel):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class HitOut(BaseModel):
    section: str
    piece: str
    score: float


class Found(BaseModel):
    hits: list[HitOut]
    sent: int                    # this many best go to the model,
    min_score: float             # if they score at least this


async def reindex(request: Request, keys: set[str], topic: str) -> None:
    # the sections behind these keys, as they are now; a key that is gone loses its points
    if not keys:
        return
    res = request.app.state.res
    current = [s for s in await knowledge.sections(res.db, topic) if s.key in keys]
    found = await run_in_threadpool(index.points, res.encoder, current)
    await index.replace(res.qdrant, res.config.collection, keys, found)


def clash(err: Exception) -> HTTPException:
    if isinstance(err, knowledge.Taken):
        return HTTPException(409, 'taken')
    return HTTPException(404, 'not_found')


@router.get('/knowledge')
async def knowledge_tree(request: Request) -> list[TopicOut]:
    return [
        TopicOut(key=t.key, title=t.title, sections=[
            SectionOut(id=s.id, heading=s.heading, text=s.text, updated_at=s.updated_at,
                       pieces=len(knowledge.Section(s.key, t.title, s.heading, s.text).pieces))
            for s in rows
        ])
        for t, rows in await knowledge.tree(request.app.state.res.db)
    ]


@router.post('/knowledge/topics', status_code=201)
async def add_topic(request: Request, body: TopicIn) -> None:
    try:
        await knowledge.add_topic(request.app.state.res.db, body.key, body.title)
    except knowledge.Taken as err:
        raise clash(err) from None


@router.put('/knowledge/topics/{key}')
async def retitle(request: Request, key: str, body: TitleIn) -> None:
    db = request.app.state.res.db
    try:
        await knowledge.retitle(db, key, body.title)
    except LookupError as err:
        raise clash(err) from None
    # the title is part of every piece of the topic
    await reindex(request, {s.key for s in await knowledge.sections(db, key)}, key)


@router.post('/knowledge/sections', status_code=201)
async def add_section(request: Request, body: SectionIn) -> dict[str, int]:
    return await save_section(request, None, body)


@router.put('/knowledge/sections/{section_id}')
async def edit_section(request: Request, section_id: int, body: SectionIn) -> dict[str, int]:
    return await save_section(request, section_id, body)


async def save_section(request: Request, section_id: int | None, body: SectionIn) -> dict[str, int]:
    db = request.app.state.res.db
    try:
        saved, old_key, key = await knowledge.save(db, section_id, body.topic, body.heading, body.text)
    except (LookupError, knowledge.Taken) as err:
        raise clash(err) from None
    await reindex(request, {key, old_key} - {None}, body.topic)
    return {'id': saved}


@router.delete('/knowledge/sections/{section_id}', status_code=204)
async def remove_section(request: Request, section_id: int) -> Response:
    try:
        key = await knowledge.remove(request.app.state.res.db, section_id)
    except LookupError as err:
        raise clash(err) from None
    await reindex(request, {key}, key.split('#')[0])
    return Response(status_code=204)


@router.get('/knowledge/versions')
async def versions(request: Request, section: int | None = None, deleted: bool = False,
                   limit: Annotated[int, Query(ge=1, le=200)] = 50) -> list[VersionOut]:
    found = await knowledge.versions(request.app.state.res.db, section, deleted, limit)
    return [VersionOut.model_validate(v) for v in found]


@router.get('/knowledge/export')
async def export(request: Request) -> Response:
    # markdown files as knowledge/ had them: a backup, and the input of make eval
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, text in (await knowledge.export(request.app.state.res.db)).items():
            archive.writestr(name, text)
    name = f'knowledge-{datetime.now(UTC):%Y-%m-%d}.zip'
    return Response(buffer.getvalue(), media_type='application/zip',
                    headers={'Content-Disposition': f'attachment; filename="{name}"'})


@router.post('/search')
async def search(request: Request, body: SearchIn) -> Found:
    # the raw text; on the site triage rewrites the question in Ukrainian first
    res = request.app.state.res
    vector = await run_in_threadpool(res.encoder.query, body.query)
    hits = await retrieval.search(res.qdrant, res.config.collection, vector, limit=8, min_score=0.0)
    return Found(hits=[HitOut(section=h.section, piece=h.piece, score=h.score) for h in hits],
                 sent=res.config.search_sections, min_score=res.config.min_score)
