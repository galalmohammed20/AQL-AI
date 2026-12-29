#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

cd "$ROOT_DIR"

echo "====================================="
echo "AQL AI - Backend Server"
echo "Framework: FastAPI"
echo "Server: Uvicorn"
echo "Host: 127.0.0.1"
echo "Port: 8000"
echo "====================================="

exec "$ROOT_DIR/.venv/bin/python" \
    -m uvicorn backend.app.api.app:app \
    --host 127.0.0.1 \
    --port 8000 \
    --workers 1 \
    --log-level info
