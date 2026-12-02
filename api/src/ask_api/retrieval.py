"""retrieval: question vector -> the closest knowledge sections in Qdrant."""

import os
from dataclasses import dataclass

from qdrant_client import AsyncQdrantClient


@dataclass(frozen=True)
class Hit:
    section: str
    topic: str
    heading: str
    text: str        # the whole section goes to the model, not the piece that matched
    piece: str       # the line that matched, for the admin's search
    score: float


def connect() -> AsyncQdrantClient:
    return AsyncQdrantClient(url=os.environ['QDRANT_URL'], api_key=os.environ['QDRANT_API_KEY'])


async def search(client: AsyncQdrantClient, collection: str, vector: list[float],
                 limit: int, min_score: float) -> list[Hit]:
    # several pieces of one section often match; the best one stands for the section
    result = await client.query_points_groups(
        collection, query=vector, group_by='section', limit=limit, group_size=1, score_threshold=min_score,
    )
    hits = []
    for group in result.groups:
        point = group.hits[0]
        payload = point.payload
        hits.append(Hit(payload['section'], payload['topic'], payload['heading'], payload['text'], payload['piece'],
                        point.score))
    return hits
