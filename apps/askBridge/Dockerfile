# syntax=docker/dockerfile:1.7

# Set platform for AMD64
FROM --platform=linux/amd64 python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN apt-get update \
 && apt-get install -y --no-install-recommends build-essential bash curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*

FROM base AS deps

# Copy shared dependencies first
COPY requirements.txt /app/requirements.txt
COPY apps/askBridge/requirements.txt /app/askBridge_requirements.txt
COPY shared/chromadb/requirements.txt /app/chromadb_requirements.txt

# Install all dependencies
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --upgrade pip && \
    pip install -r /app/requirements.txt && \
    pip install -r /app/askBridge_requirements.txt && \
    pip install -r /app/chromadb_requirements.txt

FROM base AS runtime
RUN useradd -m -u 10001 appuser

# Copy Python packages from deps stage
COPY --from=deps /usr/local/lib/python3.11 /usr/local/lib/python3.11
COPY --from=deps /usr/local/bin /usr/local/bin

# Copy application code
COPY --chown=appuser:appuser shared/ /app/shared/
COPY --chown=appuser:appuser apps/askBridge/ /app/apps/askBridge/

# Copy entrypoint
COPY --chown=appuser:appuser docker/askbridge-entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Set environment variables
ENV PYTHONPATH=/app \
    PORT=8001 \
    WORKERS=1

EXPOSE 8001

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
 CMD curl -fsS "http://localhost:${PORT}/health" >/dev/null || exit 1

USER appuser
WORKDIR /app/apps/askBridge
ENTRYPOINT ["/entrypoint.sh"]

