"""stats: journal -> numbers per UTC day and the spread of search scores."""

from collections import Counter, defaultdict
from datetime import UTC, date, datetime

from sqlalchemy.ext.asyncio import AsyncEngine

from ask_api import journal, models


def totals(questions: list[models.Question]) -> list[models.Day]:
    by_day = defaultdict(list)
    for q in questions:
        by_day[q.asked_at.astimezone(UTC).date()].append(q)
    return [
        models.Day(
            day=day, questions=len(qs), sessions=len({q.session for q in qs}),
            verdicts=dict(Counter(q.verdict for q in qs)), cost_usd=round(sum(q.cost_usd for q in qs), 6),
        )
        for day, qs in sorted(by_day.items())
    ]


def scores(questions: list[models.Question]) -> list[tuple[float, int]]:
    # e5 scores sit in a narrow band, so hundredths are the useful step
    # REAL keeps 0.78 as 0.77999997: rounded to thousandths first, then down to hundredths
    found = Counter(round(q.top_score * 1000) // 10 / 100 for q in questions if q.top_score is not None)
    return sorted(found.items())


async def roll_up(engine: AsyncEngine) -> None:
    # runs before the purge; a stored day is never counted again: the purge has started on it by then
    today = datetime.now(UTC).date()
    stored = {d.day for d in await journal.days_since(engine, date.min)}
    asked = await journal.asked_since(engine, date.min)
    await journal.keep_days(engine, [d for d in totals(asked) if d.day < today and d.day not in stored])


async def overview(engine: AsyncEngine, since: date) -> tuple[list[models.Day], list[models.Question]]:
    # stored totals, and today (and yesterday before the night run) counted from the journal
    asked = await journal.asked_since(engine, since)
    days = {d.day: d for d in await journal.days_since(engine, since)}
    for day in totals(asked):
        days.setdefault(day.day, day)
    return [days[day] for day in sorted(days)], asked
