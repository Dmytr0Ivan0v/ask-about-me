"""journal: asked questions -> PostgreSQL, kept for a limited number of days."""

import hashlib
import os
from datetime import datetime, timedelta

from sqlalchemy import REAL, BigInteger, DateTime, Identity, Numeric, Text, delete, func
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
