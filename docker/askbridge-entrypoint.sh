#!/usr/bin/env bash
set -euo pipefail

PORT=${PORT:-8001}
WORKERS=${WORKERS:-1}

export PYTHONPATH=${PYTHONPATH:-/app}

echo "[entrypoint] Starting AskBridge API on port $PORT"

# Run API server
exec uvicorn api.chat_endpoint:app \
  --host 0.0.0.0 \
  --port "$PORT" \
  --workers "$WORKERS" \
  --proxy-headers \
  --forwarded-allow-ips "*"

