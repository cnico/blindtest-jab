# syntax=docker/dockerfile:1
# Image applicative blind test : Python 3.13 slim, deps installées via uv (lock reproductible).
# Build : docker build -t blindtest-app:latest .
# Run   : voir docker-compose.yml

FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS builder
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
# Même chemin que l'image finale : uv écrit des shebangs absolus dans .venv/bin.
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

FROM python:3.13-slim-bookworm
WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"
COPY --from=builder /app/.venv /app/.venv
COPY app ./app
COPY public ./public
RUN useradd --create-home appuser \
    && mkdir -p /app/data \
    && chown -R appuser:appuser /app
USER appuser
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=3s --retries=3 --start-period=5s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:${PORT:-3000}/healthz')" || exit 1
# Forme shell : ${PORT:-3000} est honoré (PORT=3000 dans docker-compose.yml) ; exec pour
# que uvicorn reçoive SIGTERM (snapshot à l'arrêt). Ping WebSocket protocole toutes les 15 s.
CMD exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-3000} \
    --ws-ping-interval 15 --ws-ping-timeout 30
