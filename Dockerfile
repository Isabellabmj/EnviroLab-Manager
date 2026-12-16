FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.12.12 /uv /usr/local/bin/uv

WORKDIR /app

# Begge tjenester bruger samme Python-miljø og låste afhængigheder.
COPY .python-version pyproject.toml uv.lock README.md ./
COPY src/ src/
RUN uv sync --locked --no-dev --no-cache

ENV PATH="/app/.venv/bin:$PATH"
