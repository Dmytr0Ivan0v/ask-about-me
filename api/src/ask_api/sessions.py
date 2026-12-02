"""sessions: visitor session in Redis -> question count, guard strikes and the last answers."""

import json
import secrets
from dataclasses import dataclass

from redis.asyncio import Redis


@dataclass(frozen=True)
class Session:
    sid: str
    questions: int
    strikes: int
    history: list[tuple[str, str]]   # (question, answer), oldest first


async def create(redis: Redis, ttl: int) -> str:
    sid = secrets.token_urlsafe(24)
    await redis.hset(f'session:{sid}', mapping={'questions': 0, 'strikes': 0})
    await redis.expire(f'session:{sid}', ttl)
    return sid


async def load(redis: Redis, sid: str) -> Session | None:
    async with redis.pipeline() as pipe:
        pipe.hgetall(f'session:{sid}')
        pipe.lrange(f'session:{sid}:history', 0, -1)
        state, history = await pipe.execute()
    if not state:
        return None
    pairs = [tuple(json.loads(item)) for item in history]
    return Session(sid, int(state['questions']), int(state['strikes']), pairs)


async def count_question(redis: Redis, sid: str, ttl: int) -> int:
    # counted before the answer, so parallel requests can't slip past the limit
    async with redis.pipeline() as pipe:
        pipe.hincrby(f'session:{sid}', 'questions', 1)
        pipe.expire(f'session:{sid}', ttl)
        pipe.expire(f'session:{sid}:history', ttl)
        count, *_ = await pipe.execute()
    return count


async def strike(redis: Redis, sid: str) -> None:
    await redis.hincrby(f'session:{sid}', 'strikes', 1)


async def remember(redis: Redis, sid: str, question: str, answer: str, pairs: int, ttl: int) -> None:
    key = f'session:{sid}:history'
    async with redis.pipeline() as pipe:
        pipe.rpush(key, json.dumps([question, answer], ensure_ascii=False))
        pipe.ltrim(key, -pairs, -1)
        pipe.expire(key, ttl)
        await pipe.execute()


async def census(redis: Redis, strikes: int) -> tuple[int, int]:
    # open and closed sessions; a few dozen keys at most, so a scan is fine
    open_, closed = 0, 0
    async for key in redis.scan_iter(match='session:*', count=500):
        if key.endswith(':history'):
            continue
        if int(await redis.hget(key, 'strikes') or 0) >= strikes:
            closed += 1
        else:
            open_ += 1
    return open_, closed
