"""journal: asked questions -> PostgreSQL, kept for a limited number of days, and daily totals kept for good."""

import hashlib
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from ask_api.models import Day, Question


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


async def page(engine: AsyncEngine, *, verdicts: list[str], gap: str | None, lang: str | None, text: str | None,
               since: date | None, until: date | None, before: int | None, limit: int) -> list[Question]:
    # newest first; the next page starts below the last id of this one
    query = select(Question).order_by(Question.id.desc()).limit(limit)
    if verdicts:
        query = query.where(Question.verdict.in_(verdicts))
    if gap:
        query = query.where(Question.gap == gap)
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


async def one(engine: AsyncEngine, question_id: int) -> Question | None:
    async with AsyncSession(engine) as session:
        return await session.get(Question, question_id)


async def mark(engine: AsyncEngine, question_id: int, gap: str | None) -> bool:
    async with engine.begin() as conn:
        result = await conn.execute(update(Question).where(Question.id == question_id).values(gap=gap))
    return result.rowcount == 1


async def open_gaps(engine: AsyncEngine) -> int:
    async with AsyncSession(engine) as session:
        return await session.scalar(select(func.count()).select_from(Question).where(Question.gap == 'open'))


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
