"""reply: question and history -> guard verdict and the answer, part by part."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import aclosing
from dataclasses import dataclass

from openai import AsyncOpenAI
from qdrant_client import AsyncQdrantClient
from starlette.concurrency import run_in_threadpool

from ask_api import answer, guard, retrieval
from ask_api.config import Config, Llm
from ask_api.embeddings import Encoder

# verdicts that count against the session
ATTACKS = {'markup', 'moderation', 'attack', 'leak'}
# the knowledge base had no answer: nothing was found, or the model found nothing in what was
MISSED = {'no_sections', 'not_found'}


@dataclass(frozen=True)
class Outcome:
    verdict: str                 # 'answered', 'offtopic', one of MISSED or one of ATTACKS
    text: str                    # what the visitor has in the end
    query: str | None            # what was searched; None when it didn't get that far
    top_score: float | None
    usage: list[answer.Usage]    # one per model call

    @property
    def strike(self) -> bool:
        return self.verdict in ATTACKS

    @property
    def remembered(self) -> bool:
        # refused questions stay out of the history the model sees
        return remembered(self.verdict)

    def cost(self, llm: Llm) -> float:
        return sum(llm.cost(u.input_tokens, u.cached, u.cache_write, u.output_tokens) for u in self.usage)


def remembered(verdict: str) -> bool:
    return verdict != 'offtopic' and verdict not in ATTACKS


async def reply(openai: AsyncOpenAI, qdrant: AsyncQdrantClient, encoder: Encoder, config: Config,
                question: str, lang: str,
                history: list[tuple[str, str]]) -> AsyncIterator[str | Outcome]:
    # yields answer text parts, then the Outcome;
    # after a 'leak' Outcome the text sent so far must be replaced with Outcome.text
    refusal = answer.REFUSAL[lang]
    if guard.has_markup(question):
        yield refusal
        yield Outcome('markup', refusal, None, None, [])
        return

    question = ' '.join(question.split())
    flagged, (triage, triage_usage) = await asyncio.gather(
        guard.flagged(openai, config.guard, question),
        guard.triage(openai, config.llm, config.guard, question, history),
    )
    if flagged or triage.verdict != 'about_me':
        verdict = 'moderation' if flagged else triage.verdict
        yield refusal
        yield Outcome(verdict, refusal, None, None, [triage_usage])
        return

    vector = await run_in_threadpool(encoder.query, triage.query)
    hits = await retrieval.search(qdrant, config.collection, vector, config.search_sections, config.min_score)
    top = hits[0].score if hits else None
    if not hits:
        yield answer.DONT_KNOW[lang]
        yield Outcome('no_sections', answer.DONT_KNOW[lang], triage.query, None, [triage_usage])
        return

    screen, text, usage = guard.Screen(answer.CANARY, answer.NO_ANSWER), '', []
    async with aclosing(answer.stream(openai, config.llm, question, hits, history)) as parts:
        async for part in parts:
            if isinstance(part, answer.Usage):
                usage.append(part)
                continue
            safe = screen.feed(part)
            if screen.leaked:
                # the stream is dropped here, so its tokens are not counted
                yield Outcome('leak', refusal, triage.query, top, [triage_usage])
                return
            # the marker leaves a space in front of the answer
            if not text:
                safe = safe.lstrip()
            if safe:
                text += safe
                yield safe
    if tail := screen.flush():
        text += tail
        yield tail
    verdict = 'not_found' if screen.marked else 'answered'
    yield Outcome(verdict, text, triage.query, top, [triage_usage, *usage])
