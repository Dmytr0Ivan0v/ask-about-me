"""index: knowledge/*.md -> Qdrant collection, rebuilt from scratch."""

import asyncio

from qdrant_client import models

from ask_api.config import Config, load_config
from ask_api.embeddings import load_encoder
from ask_api.knowledge import load_sections
from ask_api.retrieval import connect


async def rebuild(config: Config) -> tuple[int, int]:
    sections = load_sections(config.knowledge)
    encoder = load_encoder(config.embedding_model, config.models)

    owners, pieces = [], []
    for section in sections:
        owners += [section] * len(section.pieces)
        pieces += section.pieces
    vectors = encoder.passages(pieces)

    # the section text is repeated in every piece's payload: a few hundred points, not worth a lookup
    points = [
        models.PointStruct(id=i, vector=vector, payload={
            'section': s.key, 'topic': s.topic, 'heading': s.heading, 'text': s.text,
        })
        for i, (s, vector) in enumerate(zip(owners, vectors))
    ]

    name = config.collection
    client = connect()
    try:
        if await client.collection_exists(name):
            await client.delete_collection(name)
        await client.create_collection(
            name, vectors_config=models.VectorParams(size=encoder.dim, distance=models.Distance.COSINE),
        )
        await client.create_payload_index(name, 'section', models.PayloadSchemaType.KEYWORD)
        await client.upsert(name, points=points, wait=True)
    finally:
        await client.close()
    return len(sections), len(points)


if __name__ == '__main__':
    config = load_config()
    sections, points = asyncio.run(rebuild(config))
    print(f'{config.collection}: {sections} sections, {points} points')
