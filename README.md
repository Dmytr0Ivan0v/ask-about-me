# ask-about-me

Source of [ask.devspace.pp.ua](https://ask.devspace.pp.ua): a RAG assistant that answers questions about me - experience, skills, projects. The knowledge base is in Ukrainian; questions can be in any language and get answers in the same language. If nothing relevant is found, the assistant says it doesn't know.

## How it works

1. Limits: question length, questions per session and per IP, daily OpenAI budget for the site.
2. Guard: input checks and OpenAI Moderation.
3. Retrieval: local `intfloat/multilingual-e5-small` (FastEmbed, ONNX on CPU), search in Qdrant. Below the score threshold - "I don't know", no LLM call.
4. Answer: `gpt-5.4-nano` with the found fragments, the last 5 question-answer pairs and the question; streamed over SSE.
5. Sessions and counters in Redis; questions in PostgreSQL for 90 days, without IP.

No LangChain - `openai`, `qdrant-client` and `fastembed` directly. The model has no tools.

## Layout

- `api/` - FastAPI under `/api`, settings in `api/config.yaml`, secrets in `.env`.
- `deploy/` - Dockerfile, compose for dev and prod.
- `knowledge/` - the knowledge base, not in the repo.

## Knowledge base

Markdown in Ukrainian, one file per topic; each `##` section is one chunk. Kept out of git and copied to the server separately.

## Development

Needs Docker and uv.

```bash
cp .env.example .env
make install   # uv sync
make infra     # qdrant, redis, postgres
make api       # http://127.0.0.1:8041
make test
```

## Production

`make prod` on the server, with `.env`, `knowledge/` and `models/` next to the checkout. One uvicorn worker (the embedding model is loaded per process), read-only container, non-root. Qdrant, Redis and PostgreSQL have no published ports and still require a key or password. Qdrant is reached over plain HTTP inside the compose network, so `qdrant-client` warns about the API key once at start.
