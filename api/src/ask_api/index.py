"""index: knowledge sections -> points in Qdrant, the whole collection at start or a few sections after an edit."""

import asyncio
import uuid

from qdrant_client import AsyncQdrantClient, models

from ask_api import db, knowledge
from ask_api.config import Config, load_config
from ask_api.embeddings import Encoder, load_encoder
from ask_api.retrieval import connect


def points(encoder: Encoder, sections: list[knowledge.Section]) -> list[models.PointStruct]:
    owners, pieces = [], []
    for section in sections:
        owners += [section] * len(section.pieces)
        pieces += section.pieces
    # the section text is repeated in every piece's payload: a few hundred points, not worth a lookup
    return [
        models.PointStruct(id=str(uuid.uuid4()), vector=vector, payload={
            'section': s.key, 'topic': s.topic, 'heading': s.heading, 'text': s.text, 'piece': piece,
        })
        for s, piece, vector in zip(owners, pieces, encoder.passages(pieces), strict=True)
    ]


async def rebuild(client: AsyncQdrantClient, encoder: Encoder, name: str, sections: list[knowledge.Section]) -> int:
    found = points(encoder, sections)
    if await client.collection_exists(name):
        await client.delete_collection(name)
    await client.create_collection(
        name, vectors_config=models.VectorParams(size=encoder.dim, distance=models.Distance.COSINE),
    )
    await client.create_payload_index(name, 'section', models.PayloadSchemaType.KEYWORD)
    await client.upsert(name, points=found, wait=True)
    return len(found)


async def replace(client: AsyncQdrantClient, name: str, keys: set[str], found: list[models.PointStruct]) -> None:
    # the new points first, then the old ones of these sections: search never finds a section missing;
    # no new points means the section was deleted
    stale = models.Filter(must=[models.FieldCondition(key='section', match=models.MatchAny(any=sorted(keys)))])
    if found:
        await client.upsert(name, points=found, wait=True)
        stale.must_not = [models.HasIdCondition(has_id=[p.id for p in found])]
    await client.delete(name, points_selector=models.FilterSelector(filter=stale), wait=True)


async def main(config: Config) -> None:
    engine = db.connect()
    client = connect()
    try:
        seeded = await knowledge.seed(engine, config.knowledge)
        if seeded:
            print(f'{config.knowledge}: {seeded} sections imported into PostgreSQL')
        sections = await knowledge.sections(engine)
        encoder = load_encoder(config.embedding_model, config.models)
        count = await rebuild(client, encoder, config.collection, sections)
        print(f'{config.collection}: {len(sections)} sections, {count} points')
    finally:
        await client.close()
        await engine.dispose()


if __name__ == '__main__':
    asyncio.run(main(load_config()))
