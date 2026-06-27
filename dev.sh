#!/usr/bin/env bash
# Start LiteQuery: backend (:8000, uv-managed) + frontend dev (:5173).
set -e
cd "$(dirname "$0")"

echo "[1/2] backend  -> http://127.0.0.1:8000  (docs: /docs)"
( cd backend && uv run litequery ) &
BACK_PID=$!

echo "[2/2] frontend -> http://127.0.0.1:5173"
( cd frontend && yarn dev ) &
FRONT_PID=$!

trap "echo '\\nstopping...'; kill $$BACK_PID $$FRONT_PID 2>/dev/null; exit 0" INT TERM
wait
