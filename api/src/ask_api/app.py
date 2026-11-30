"""app: HTTP routes of the assistant API under /api."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from ask_api.config import load_config


@asynccontextmanager
async def lifespan(app: FastAPI):
    # fail at start, not on the first request
    app.state.config = load_config()
    yield


# no /docs: the API serves the site only
app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get('/api/health')
def health() -> dict[str, str]:
    return {'status': 'ok'}
