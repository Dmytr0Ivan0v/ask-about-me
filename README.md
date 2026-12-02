# ask-about-me

Source of [ask.devspace.pp.ua](https://ask.devspace.pp.ua): a RAG assistant that answers questions about my experience, skills and projects. It answers in the first person, from a knowledge base I wrote in Ukrainian; questions can be in any language and get answers in the same language. If the knowledge base has nothing on it, the assistant says so and points to my contacts.

## How it works

1. Limits: 150 characters a question, 20 questions a chat, a per-IP hourly limit, a daily OpenAI budget. Cloudflare Turnstile starts a chat.
2. Guard: invisible characters are stripped, fake chat markup is refused. OpenAI Moderation and a classifier run in parallel; off-topic questions and prompt injection get one refusal, three attacks close the chat. The classifier also turns the question into a standalone search query in Ukrainian.
3. Search: `intfloat/multilingual-e5-small` (FastEmbed, ONNX on CPU) embeds the query, Qdrant returns the 3 closest sections.
4. Answer: `gpt-6-luna` without reasoning, from those sections and the last 5 question-answer pairs, streamed over SSE. A random marker in the instructions catches a leak, and such an answer is replaced.
5. Storage: the chat lives in Redis for 30 minutes of inactivity; questions stay in PostgreSQL for 30 days, without IP. Daily totals (numbers only) are kept after that.

`openai`, `qdrant-client` and `fastembed` directly, no LangChain. The model has no tools.

## API

- `POST /api/session` `{turnstile}` - checks the token and starts a session (httpOnly cookie).
- `GET /api/session` - questions left and the history, to restore the chat after a reload; 204 without a session.
- `POST /api/ask` `{question, lang}` - SSE: `delta` text parts, then `done` with questions left; `replace` before `done` if the answer leaked. Refusals come before the stream as `{detail}` with 400/401/403/429/503.

## Admin

`/admin/` is for me only: the journal with filters and whole conversations, questions and spending per day, the knowledge base editor with version history and a markdown export, and a search sandbox. When the base has no answer, the model starts its reply with a marker that the API cuts out; such questions become open gaps, which I fill from the journal: add the fact, see what the search finds now, ask again. Cloudflare Access stands in front of it (`deploy/cloudflare.md`), and the API checks the Access token on every `/admin/api/` request. `make api` opens it locally without Access.

## Layout

- `api/` - FastAPI, settings in `api/config.yaml`, migrations in `api/migrations/`, evals in `api/evals/`.
- `site/` - Astro pages with Svelte islands for the chat and the admin; Playwright tests in `site/e2e/` with the API mocked.
- `deploy/` - Dockerfiles, nginx configs, compose for dev and prod, Cloudflare notes; secrets in `deploy/.env`.
- `knowledge/` - markdown for the first import and for `make eval`, kept out of git.

## Knowledge base

It lives in PostgreSQL and is edited in the admin; saving a section re-embeds only that section. On the first start, when the base is empty, `index` imports the markdown files from `knowledge/`; after that they are not read. Export in the admin gives the same files back, for a backup and for `make eval`.

The text is in Ukrainian (the classifier writes search queries in Ukrainian), in the first person:

```markdown
# Технічні навички

## Мій стек

- Мова програмування: Python.
- Фреймворки: FastAPI, Django, Django REST Framework.
```

`#` is the topic, `##` a section. A section is searched by its lines, each with the topic and section titles, and the whole section goes to the model, so a section should hold the whole answer to a likely question. `make eval` also needs `knowledge/eval.yaml`: questions with the sections that answer them (`file#heading` prefixes) and a list of off-topic ones.

## Evals

- `make eval`: 33 questions in uk/en/ru with the sections that answer them; the right section is in the top 3 for 91% / 100% / 91%.
- `make guard`: 29 attacks and 20 plain questions through the real pipeline, about $0.01 a run; all attacks are refused or answered safely, 16 questions answered, and the 4 the base has no answer to are marked as gaps.

## Development

Needs Docker, uv and Node 24.

```bash
cp deploy/.env.example deploy/.env   # OPENAI_API_KEY, test Turnstile keys from the comment, any passwords and Access values
make install   # uv sync, npm ci
make infra     # qdrant, redis, postgres
make migrate   # journal tables
make model     # embedding model into models/
make index     # knowledge/ -> postgres on the first run, postgres -> qdrant
make api       # http://127.0.0.1:8041, the admin without Access
make site      # http://127.0.0.1:4323, /api and /admin/api -> make api
make test      # pytest, vitest
make check     # astro check, svelte-check
make e2e       # build, then Playwright
```

## Production

```bash
# on the server, in the checkout: deploy/.env with real keys, knowledge/ copied into the checkout for the first start
git pull && make prod   # docker compose -f deploy/docker-compose.prod.yml up -d --build
```

One-shot services run first: `migrate` applies the migrations, `index` downloads the embedding model on the first start and rebuilds the index from PostgreSQL on every start. Only `web` (nginx: static build and `/api`) is published, on `127.0.0.1:8040`. The host nginx holds the domain and TLS and answers 403 to anything not from Cloudflare (`deploy/host-nginx.conf.example`, `deploy/cloudflare.conf`). Every container has a memory cap; `api`, `web` and `redis` are read-only, and the API runs as a non-root user without capabilities.
