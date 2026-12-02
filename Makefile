DEV = docker compose -f deploy/docker-compose.yml
PROD = docker compose -f deploy/docker-compose.prod.yml

.PHONY: install model infra down migrate migration api site index eval guard test check e2e image prod

install:
	cd api && uv sync
	cd site && npm ci

# ~470 MB into models/; the api container runs as another uid
model:
	cd api && uv run python -m ask_api.embeddings
	chmod -R a+rX models

# qdrant :6340, redis :6390, postgres :5440
infra:
	$(DEV) up -d

down:
	$(DEV) down

migrate:
	cd api && uv run --env-file ../deploy/.env alembic upgrade head

# make migration m='add some column'; compares the models with the dev database
migration:
	cd api && uv run --env-file ../deploy/.env alembic revision --autogenerate -m '$(m)'

# the admin is open here: dev.py skips the Cloudflare Access check
api:
	cd api && uv run --env-file ../deploy/.env uvicorn dev:app --reload --port 8041

# http://127.0.0.1:4323; /api goes to make api
site:
	cd site && npm run dev

index:
	cd api && uv run --env-file ../deploy/.env python -m ask_api.index

eval:
	cd api && uv run python evals/search.py

# attacks and plain questions through the real pipeline; spends about $0.01
guard:
	cd api && uv run --env-file ../deploy/.env python evals/guard.py

test:
	cd api && uv run pytest
	cd site && npm test

check:
	cd site && npm run check

# the built site in Chromium, with the API and Turnstile mocked
e2e:
	cd site && npm run build && npm run e2e

image:
	$(PROD) build

# on the server; needs deploy/.env and knowledge/
prod:
	$(PROD) up -d --build
