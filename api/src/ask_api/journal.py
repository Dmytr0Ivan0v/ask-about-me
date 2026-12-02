"""journal: asked questions -> PostgreSQL, kept for a limited number of days, and daily totals kept for good."""

import hashlib
import os
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import REAL, BigInteger, DateTime, Identity, Numeric, Text, delete, func, or_, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    type_annotation_map = {str: Text}


class Question(Base):
    __tablename__ = 'questions'

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    asked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    session: Mapped[str]                 # see session_key
    lang: Mapped[str]                    # of the interface, not of the question
    question: Mapped[str]
    search_query: Mapped[str | None]     # the question as triage rewrote it; None if refused before search
    answer: Mapped[str]
    top_score: Mapped[float | None] = mapped_column(REAL)    # None when nothing was found
    verdict: Mapped[str]                 # see reply.Outcome
    input_tokens: Mapped[int]
    output_tokens: Mapped[int]
    cost_usd: Mapped[float] = mapped_column(Numeric(10, 6, asdecimal=False))


class Day(Base):
    # numbers only, no texts: these stay after the questions are purged
    __tablename__ = 'days'

    day: Mapped[date] = mapped_column(primary_key=True)     # UTC
    questions: Mapped[int]
    sessions: Mapped[int]
    verdicts: Mapped[dict[str, int]] = mapped_column(JSONB)  # {'answered': 12, 'offtopic': 1}
    cost_usd: Mapped[float] = mapped_column(Numeric(10, 6, asdecimal=False))


def connect() -> AsyncEngine:
    # the password comes separately, not inside the URL
    url = make_url(os.environ['DATABASE_URL']).set(
        drivername='postgresql+asyncpg',
        username=os.environ['POSTGRES_USER'],
        password=os.environ['POSTGRES_PASSWORD'],
        database=os.environ['POSTGRES_DB'],
    )
    return create_async_engine(url, pool_size=4, max_overflow=0)


def session_key(sid: str) -> str:
    # sid is a cookie; a hash is enough to group a session's questions
    return hashlib.sha256(sid.encode()).hexdigest()[:16]


async def write(engine: AsyncEngine, question: Question) -> None:
    async with AsyncSession(engine) as session, session.begin():
        session.add(question)


async def purge(engine: AsyncEngine, days: int) -> None:
    async with engine.begin() as conn:
        await conn.execute(delete(Question).where(Question.asked_at < func.now() - timedelta(days=days)))


def midnight(day: date) -> datetime:
    return datetime.combine(day, time(), UTC)


async def page(engine: AsyncEngine, *, verdicts: list[str], lang: str | None, text: str | None,
               since: date | None, until: date | None, before: int | None, limit: int) -> list[Question]:
    # newest first; the next page starts below the last id of this one
    query = select(Question).order_by(Question.id.desc()).limit(limit)
    if verdicts:
        query = query.where(Question.verdict.in_(verdicts))
    if lang:
        query = query.where(Question.lang == lang)
    if text:
        query = query.where(or_(Question.question.icontains(text, autoescape=True),
                                Question.answer.icontains(text, autoescape=True)))
    if since:
        query = query.where(Question.asked_at >= midnight(since))
    if until:
        query = query.where(Question.asked_at < midnight(until + timedelta(days=1)))
    if before:
        query = query.where(Question.id < before)
    async with AsyncSession(engine) as session:
        return list(await session.scalars(query))


async def conversation(engine: AsyncEngine, key: str) -> list[Question]:
    async with AsyncSession(engine) as session:
        return list(await session.scalars(select(Question).where(Question.session == key).order_by(Question.id)))


async def remove(engine: AsyncEngine, question_id: int) -> bool:
    async with engine.begin() as conn:
        result = await conn.execute(delete(Question).where(Question.id == question_id))
    return result.rowcount == 1


async def asked_since(engine: AsyncEngine, since: date) -> list[Question]:
    async with AsyncSession(engine) as session:
        return list(await session.scalars(select(Question).where(Question.asked_at >= midnight(since))))


async def days_since(engine: AsyncEngine, since: date) -> list[Day]:
    async with AsyncSession(engine) as session:
        return list(await session.scalars(select(Day).where(Day.day >= since)))


async def keep_days(engine: AsyncEngine, days: list[Day]) -> None:
    async with AsyncSession(engine) as session, session.begin():
        session.add_all(days)
