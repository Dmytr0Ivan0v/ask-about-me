"""app: HTTP routes of the assistant API under /api, and the admin ones."""

import os
from collections.abc import AsyncIterable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

import httpx2
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.sse import EventSourceResponse, ServerSentEvent
from openai import AsyncOpenAI
from pydantic import BaseModel
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine
from starlette.concurrency import run_in_threadpool

from ask_api import access, admin, guard, journal, limits, retrieval, sessions, stats, turnstile
from ask_api.config import Config, load_config
from ask_api.embeddings import load_encoder
from ask_api.reply import Outcome, reply

COOKIE = 'sid'


@dataclass(frozen=True)
class Resources:
    config: Config
    encoder: Any                 # embeddings.Encoder; a stub in tests
    qdrant: Any
    redis: Redis
    journal: AsyncEngine
    openai: AsyncOpenAI
    http: httpx2.AsyncClient
    ip_salt: str
    turnstile_secret: str
    access: access.Access


async def open_resources(config: Config) -> Resources:
    # a missing variable fails here, at start
    return Resources(
        config=config,
        encoder=await run_in_threadpool(load_encoder, config.embedding_model, config.models),
        qdrant=retrieval.connect(),
        # passwords come separately, not inside the URLs
        redis=Redis.from_url(os.environ['REDIS_URL'], password=os.environ['REDIS_PASSWORD'], decode_responses=True),
        journal=journal.connect(),
        openai=AsyncOpenAI(),
        http=httpx2.AsyncClient(),
        ip_salt=os.environ['IP_SALT'],
        turnstile_secret=os.environ['TURNSTILE_SECRET'],
        access=access.Access(os.environ['ACCESS_TEAM_DOMAIN'], os.environ['ACCESS_AUD']),
    )


async def close_resources(res: Resources) -> None:
    await res.qdrant.close()
    await res.redis.aclose()
    await res.journal.dispose()
    await res.openai.close()
    await res.http.aclose()


async def nightly(engine: AsyncEngine, days: int) -> None:
    await stats.roll_up(engine)
    await journal.purge(engine, days)


@asynccontextmanager
async def lifespan(app: FastAPI):
    res = await open_resources(load_config())
    app.state.res = res
    scheduler = AsyncIOScheduler(timezone=UTC)
    # at start, then nightly; a failed run is logged and the next one still comes
    scheduler.add_job(nightly, 'cron', hour=3, args=[res.journal, res.config.journal_days],
                      next_run_time=datetime.now(UTC), misfire_grace_time=3600, coalesce=True)
    scheduler.start()
    yield
    scheduler.shutdown()
    await close_resources(res)


# no /docs: the API serves the site only
app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(admin.router)


class NewSession(BaseModel):
    turnstile: str


class Question(BaseModel):
    question: str
    lang: Literal['en', 'uk'] = 'en'


@app.get('/api/health')
def health() -> dict[str, str]:
    return {'status': 'ok'}


@app.post('/api/session')
async def new_session(body: NewSession, request: Request, response: Response) -> dict:
    res: Resources = request.app.state.res
    if not await turnstile.verify(res.http, res.turnstile_secret, body.turnstile, request.client.host):
        raise HTTPException(403, 'turnstile')
    ttl = res.config.limits.session_ttl_minutes * 60
    sid = await sessions.create(res.redis, ttl)
    # a session cookie; Redis drops the session after ttl idle
    response.set_cookie(COOKIE, sid, httponly=True, secure=True, samesite='strict', path='/api')
    return {'questions_left': res.config.limits.questions_per_session, 'history': []}


@app.get('/api/session', response_model=None)
async def get_session(request: Request, sid: Annotated[str | None, Cookie()] = None) -> dict | Response:
    res: Resources = request.app.state.res
    session = await sessions.load(res.redis, sid) if sid else None
    if not session:
        # nothing to restore is the usual first visit, not an error
        return Response(status_code=204)
    return {
        'questions_left': max(res.config.limits.questions_per_session - session.questions, 0),
        'history': [{'question': q, 'answer': a} for q, a in session.history],
    }


@dataclass(frozen=True)
class Admitted:
    res: Resources
    session: sessions.Session
    question: str
    lang: str
    asked: int                   # this question's number in the session


async def admit(body: Question, request: Request, sid: Annotated[str | None, Cookie()] = None) -> Admitted:
    # a dependency: inside the stream the 200 is already sent
    res: Resources = request.app.state.res
    lim = res.config.limits
    question = guard.clean(body.question)
    if not question:
        raise HTTPException(400, 'empty')
    if len(question) > lim.question_chars:
        raise HTTPException(400, 'too_long')
    session = await sessions.load(res.redis, sid) if sid else None
    if not session:
        raise HTTPException(401, 'no_session')
    if session.strikes >= lim.guard_strikes:
        raise HTTPException(403, 'closed')
    if await limits.spent_today(res.redis) >= lim.daily_budget_usd:
        raise HTTPException(503, 'budget')
    if await limits.count_ip(res.redis, request.client.host, res.ip_salt) > lim.ip_questions_per_hour:
        raise HTTPException(429, 'ip_limit')
    asked = await sessions.count_question(res.redis, session.sid, lim.session_ttl_minutes * 60)
    if asked > lim.questions_per_session:
        raise HTTPException(429, 'session_limit')
    return Admitted(res, session, question, body.lang, asked)


@app.post('/api/ask', response_class=EventSourceResponse)
async def ask(a: Annotated[Admitted, Depends(admit)]) -> AsyncIterable[ServerSentEvent]:
    res, lim = a.res, a.res.config.limits
    async for part in reply(res.openai, res.qdrant, res.encoder, res.config, a.question, a.lang, a.session.history):
        if isinstance(part, str):
            yield ServerSentEvent(event='delta', data=part)
        else:
            outcome: Outcome = part
    if outcome.verdict == 'leak':
        yield ServerSentEvent(event='replace', data=outcome.text)

    cost = sum(res.config.llm.cost(u.input_tokens, u.cached, u.cache_write, u.output_tokens) for u in outcome.usage)
    await limits.charge(res.redis, cost)
    if outcome.strike:
        await sessions.strike(res.redis, a.session.sid)
    elif outcome.verdict != 'offtopic':
        # refused questions stay out of the history the model sees
        await sessions.remember(res.redis, a.session.sid, a.question, outcome.text, lim.history_pairs,
                                lim.session_ttl_minutes * 60)
    await journal.write(res.journal, journal.Question(
        session=journal.session_key(a.session.sid), lang=a.lang, question=a.question,
        search_query=outcome.query, answer=outcome.text, top_score=outcome.top_score, verdict=outcome.verdict,
        input_tokens=sum(u.input_tokens for u in outcome.usage),
        output_tokens=sum(u.output_tokens for u in outcome.usage), cost_usd=cost,
    ))
    yield ServerSentEvent(event='done', data={'questions_left': max(lim.questions_per_session - a.asked, 0)})
