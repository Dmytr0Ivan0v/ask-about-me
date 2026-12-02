"""db: environment -> the PostgreSQL engine."""

import os

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine


def connect() -> AsyncEngine:
    # the password comes separately, not inside the URL
    url = make_url(os.environ['DATABASE_URL']).set(
        drivername='postgresql+asyncpg',
        username=os.environ['POSTGRES_USER'],
        password=os.environ['POSTGRES_PASSWORD'],
        database=os.environ['POSTGRES_DB'],
    )
    return create_async_engine(url, pool_size=4, max_overflow=0)
