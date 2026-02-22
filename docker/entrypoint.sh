#!/usr/bin/env bash
set -euo pipefail

ROLE=${SERVICE_ROLE:-all} # api | worker | all
PORT=${PORT:-8000}
WORKERS=${WORKERS:-1}
CELERY_LOG_LEVEL=${CELERY_LOG_LEVEL:-info}
CELERY_CONCURRENCY=${CELERY_CONCURRENCY:-1}

export PYTHONPATH=${PYTHONPATH:-/app}

# Sensible defaults for Redis when running in single-container mode
export CELERY_BROKER_URL=${CELERY_BROKER_URL:-redis://localhost:6379/0}
export CELERY_RESULT_BACKEND=${CELERY_RESULT_BACKEND:-redis://localhost:6379/0}

echo "[entrypoint] SERVICE_ROLE=$ROLE"

case "$ROLE" in
  api)
    exec uvicorn apps.diligenceBridge.main:app \
      --host 0.0.0.0 \
      --port "$PORT" \
      --workers "$WORKERS" \
      --proxy-headers \
      --forwarded-allow-ips "*"
    ;;
  worker)
    exec celery -A apps.diligenceBridge.worker.task_queue.celery_app worker \
      --loglevel="$CELERY_LOG_LEVEL" \
      --concurrency "$CELERY_CONCURRENCY"
    ;;
  all)
    echo "[entrypoint] Starting Redis, Celery worker, and API"
    mkdir -p /app/data
    # Start Redis in background (in-memory; no persistence by default here)
    redis-server --port 6379 --bind 127.0.0.1 --dir /app/data --save '' --appendonly no &
    REDIS_PID=$!
    echo "[entrypoint] redis-server pid=$REDIS_PID"

    # Start Celery worker in background
    celery -A apps.diligenceBridge.worker.task_queue.celery_app worker \
      --loglevel="$CELERY_LOG_LEVEL" \
      --concurrency "$CELERY_CONCURRENCY" &
    CELERY_PID=$!
    echo "[entrypoint] celery worker pid=$CELERY_PID"

    # Forward signals and wait
    term_handler() {
      echo "[entrypoint] Caught termination signal, shutting down..."
      kill -TERM "$CELERY_PID" 2>/dev/null || true
      kill -TERM "$REDIS_PID" 2>/dev/null || true
      wait "$CELERY_PID" 2>/dev/null || true
      wait "$REDIS_PID" 2>/dev/null || true
      exit 0
    }
    trap term_handler INT TERM

    # Run API in foreground
  uvicorn apps.diligenceBridge.main:app --host 0.0.0.0 --port "$PORT" --workers "$WORKERS" --proxy-headers --forwarded-allow-ips "*"
    ;;
  *)
    echo "[entrypoint] Unknown SERVICE_ROLE: $ROLE (expected 'api' or 'worker')" >&2
    exit 1
    ;;
esac
