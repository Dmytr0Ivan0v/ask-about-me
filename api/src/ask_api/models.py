"""models: the PostgreSQL tables of the journal and the knowledge base."""

from datetime import date, datetime

from sqlalchemy import REAL, BigInteger, DateTime, ForeignKey, Identity, Numeric, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    type_annotation_map = {str: Text}


class Question(Base):
    __tablename__ = 'questions'

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    asked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    session: Mapped[str]                 # see journal.session_key
    lang: Mapped[str]                    # of the interface, not of the question
    question: Mapped[str]
    search_query: Mapped[str | None]     # the question as triage rewrote it; None if refused before search
    answer: Mapped[str]
    top_score: Mapped[float | None] = mapped_column(REAL)    # None when nothing was found
    verdict: Mapped[str]                 # see reply.Outcome
    input_tokens: Mapped[int]
    output_tokens: Mapped[int]
    cost_usd: Mapped[float] = mapped_column(Numeric(10, 6, asdecimal=False))
    gap: Mapped[str | None]              # 'open': the base should answer it, 'closed': now it does


class Day(Base):
    # numbers only, no texts: these stay after the questions are purged
    __tablename__ = 'days'

    day: Mapped[date] = mapped_column(primary_key=True)     # UTC
    questions: Mapped[int]
    sessions: Mapped[int]
    verdicts: Mapped[dict[str, int]] = mapped_column(JSONB)  # {'answered': 12, 'offtopic': 1}
    cost_usd: Mapped[float] = mapped_column(Numeric(10, 6, asdecimal=False))


class Topic(Base):
    __tablename__ = 'topics'

    key: Mapped[str] = mapped_column(primary_key=True)     # 'experience', the file name on export
    title: Mapped[str]
    position: Mapped[int]


class Section(Base):
    __tablename__ = 'sections'
    __table_args__ = (UniqueConstraint('topic', 'heading'),)

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    topic: Mapped[str] = mapped_column(ForeignKey('topics.key'))
    heading: Mapped[str]
    text: Mapped[str]
    position: Mapped[int]
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    @property
    def key(self) -> str:
        return f'{self.topic}#{self.heading}'


class SectionVersion(Base):
    # every saved state, and the last one of a deleted section; nothing is removed from here
    __tablename__ = 'section_versions'

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    section_id: Mapped[int] = mapped_column(index=True)     # no foreign key: deleted sections keep theirs
    topic: Mapped[str]
    heading: Mapped[str]
    text: Mapped[str]
    deleted: Mapped[bool]
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
