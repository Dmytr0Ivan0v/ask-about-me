"""migrations: models -> PostgreSQL schema, run by alembic."""

import asyncio

from alembic import context
from sqlalchemy import Connection

from ask_api import db, models


def migrate(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=models.Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run() -> None:
    engine = db.connect()
    async with engine.connect() as connection:
        await connection.run_sync(migrate)
    await engine.dispose()


asyncio.run(run())
