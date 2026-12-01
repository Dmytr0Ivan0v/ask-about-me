FROM ghcr.io/astral-sh/uv:0.12.15 AS uv

FROM python:3.14-slim
COPY --from=uv /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv UV_PYTHON_DOWNLOADS=never
# the model goes to /ask/models; Hugging Face keeps its logs and locks here, on the tmpfs
ENV HF_HOME=/tmp/huggingface
WORKDIR /ask/api
COPY api/pyproject.toml api/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY api/ ./
# models/ is a named volume: it takes this owner when docker creates it
RUN uv sync --locked --no-dev && useradd --system --no-create-home --uid 10001 api \
    && mkdir /ask/models && chown api /ask/models
USER api
EXPOSE 8000
# one worker: the embedding model is loaded per process
CMD ["/opt/venv/bin/uvicorn", "ask_api.app:app", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "*", "--no-server-header", \
     "--limit-concurrency", "64", "--timeout-keep-alive", "5"]
