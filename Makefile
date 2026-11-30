DEV = docker compose --env-file .env -f deploy/docker-compose.yml
PROD = docker compose --env-file .env -f deploy/docker-compose.prod.yml

.PHONY: install infra down api test image prod

install:
	cd api && uv sync

# qdrant :6340, redis :6390, postgres :5440
infra:
	$(DEV) up -d

down:
	$(DEV) down

api:
	cd api && uv run --env-file ../.env uvicorn ask_api.app:app --reload --port 8041

test:
	cd api && uv run pytest

image:
	$(PROD) build

# on the server; needs .env, knowledge/ and models/
prod:
	$(PROD) up -d --build
