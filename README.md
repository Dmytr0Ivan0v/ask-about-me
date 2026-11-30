# ask-about-me

Source of [ask.devspace.pp.ua](https://ask.devspace.pp.ua): a RAG assistant that answers questions about me - experience, skills, projects. The knowledge base is in Ukrainian; questions can be in any language and get answers in the same language. If nothing relevant is found, the assistant says it doesn't know.

## How it works

1. Limits: question length, questions per session and per IP, daily OpenAI budget for the site.
2. Guard: input checks and OpenAI Moderation.
3. Retrieval: local `intfloat/multilingual-e5-small` (FastEmbed, ONNX on CPU), top 3 sections from Qdrant.
4. Answer: `gpt-5.4-nano` with the found sections, the last 5 question-answer pairs and the question; streamed over SSE. If the sections don't answer the question, the model says so.
5. Sessions and counters in Redis; questions in PostgreSQL for 90 days, without IP.

No LangChain - `openai`, `qdrant-client` and `fastembed` directly. The model has no tools.

## Layout

- `api/` - FastAPI under `/api`, settings in `api/config.yaml`; `api/evals/` - search quality checks, not part of the service.
- `deploy/` - Dockerfile, compose for dev and prod, secrets in `deploy/.env`.
- `knowledge/` - the knowledge base, not in the repo.

## Knowledge base

Markdown in Ukrainian, one file per topic, `##` sections. Kept out of git and copied to the server separately.

A section is searched by its lines (paragraphs and list items, each with the file and section titles), and the whole section goes to the model. Long sections as one vector got blurred, and one of them was over e5's 512 tokens.

## Search eval

`make eval`: 33 questions (11 per language) with the sections that answer them, plus off-topic ones; in memory, no Qdrant.

| Model | Size | hit@1 uk / en / ru | hit@3 uk / en / ru |
|---|---|---|---|
| `intfloat/multilingual-e5-small` | 470 MB | 82% / 82% / 73% | 91% / 100% / 91% |
| `paraphrase-multilingual-mpnet-base-v2` | 1.1 GB | 91% / 82% / 64% | 100% / 100% / 100% |

One question is 9 points, so the two are about even; e5 is half the size. Its scores don't tell on-topic from junk: `???` gets 0.827, while right sections score from 0.799 (median 0.842). So there is no "I don't know" threshold - only `min_score: 0.75` against junk, and the model decides from the sections it gets.

## Development

Needs Docker and uv.

```bash
cp deploy/.env.example deploy/.env
make install   # uv sync
make infra     # qdrant, redis, postgres
make model     # embedding model into models/
make index     # knowledge/ -> qdrant
make api       # http://127.0.0.1:8041
make eval
make test
```

## Production

On the server, with `deploy/.env` filled in and `knowledge/` next to the checkout:

```bash
docker compose -f deploy/docker-compose.prod.yml up -d          # add --build after code changes
```

The one-shot `index` service downloads the embedding model into a volume on the first start (~470 MB, a few minutes) and rebuilds the Qdrant index from `knowledge/` on every start; the API starts after it.

One uvicorn worker (the model is loaded per process), read-only containers, non-root. Qdrant, Redis and PostgreSQL have no published ports and still require a key or password. Qdrant is reached over plain HTTP inside the compose network, so `qdrant-client` warns about the API key once at start.
