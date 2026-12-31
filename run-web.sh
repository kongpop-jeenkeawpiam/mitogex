#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export MITOGEX_ROOT_DIR="${MITOGEX_ROOT_DIR:-$ROOT_DIR}"
export MITOGEX_DATA_DIR="${MITOGEX_DATA_DIR:-$ROOT_DIR/data}"
export MITOGEX_PIPELINE_MODE="${MITOGEX_PIPELINE_MODE:-mock}"
export MITOGEX_SERVE_FRONTEND="${MITOGEX_SERVE_FRONTEND:-true}"
HOST="${MITOGEX_HOST:-0.0.0.0}"
PORT="${MITOGEX_PORT:-8000}"

if [ ! -f "$ROOT_DIR/frontend/dist/index.html" ]; then
    echo "Building frontend bundle..."
    (cd "$ROOT_DIR/frontend" && npm install && npm run build)
fi

echo "Starting MitoGEx Web Platform on http://localhost:${PORT} (mode=${MITOGEX_PIPELINE_MODE})"
cd "$ROOT_DIR/backend"
exec python3 -m uvicorn app.main:app --host "$HOST" --port "$PORT"
