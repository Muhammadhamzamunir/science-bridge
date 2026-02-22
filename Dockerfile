# syntax=docker/dockerfile:1.7

FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN apt-get update \
 && apt-get install -y --no-install-recommends build-essential bash curl ca-certificates redis-server \
 && rm -rf /var/lib/apt/lists/*

FROM base AS deps
COPY requirements.txt ./
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --upgrade pip && pip install -r requirements.txt

FROM base AS runtime
RUN useradd -m -u 10001 appuser

COPY --from=deps /usr/local/lib/python3.11 /usr/local/lib/python3.11
COPY --from=deps /usr/local/bin /usr/local/bin

COPY --chown=appuser:appuser . /app

COPY --chown=appuser:appuser docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENV SERVICE_ROLE=all \
    PORT=8000 \
    WORKERS=1 \
    CELERY_LOG_LEVEL=info \
    CELERY_CONCURRENCY=1

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
 CMD bash -lc 'if [ "$SERVICE_ROLE" = "api" ]; then curl -fsS "http://localhost:${PORT}/health" >/dev/null || exit 1; else exit 0; fi'

USER appuser
ENTRYPOINT ["/entrypoint.sh"]