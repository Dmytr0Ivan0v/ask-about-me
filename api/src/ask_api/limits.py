"""limits: questions per IP per hour and the site's daily OpenAI spend, in Redis."""

import hashlib
import time
from datetime import UTC, datetime

from redis.asyncio import Redis


async def count_ip(redis: Redis, ip: str, salt: str) -> int:
    # only a salted hash of the address reaches Redis
    digest = hashlib.sha256(f'{salt}:{ip}'.encode()).hexdigest()[:16]
    key = f'ip:{digest}:{int(time.time() // 3600)}'
    async with redis.pipeline() as pipe:
        pipe.incr(key)
        pipe.expire(key, 3600)
        count, _ = await pipe.execute()
    return count


def budget_key() -> str:
    return f'budget:{datetime.now(UTC):%Y-%m-%d}'


async def spent_today(redis: Redis) -> float:
    # kept in millionths of a dollar: INCRBY works on integers
    return int(await redis.get(budget_key()) or 0) / 1_000_000


async def charge(redis: Redis, usd: float) -> None:
    key = budget_key()
    async with redis.pipeline() as pipe:
        pipe.incrby(key, round(usd * 1_000_000))
        pipe.expire(key, 2 * 86400)
        await pipe.execute()
