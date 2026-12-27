#!/usr/bin/env bash
# Start everything for local development: bundled Postgres, the API, and Vite.
# Ctrl-C stops all three.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

python3 "$ROOT/scripts/dev_db.py"
export DATABASE_URL="${DATABASE_URL:-postgresql+asyncpg://postgres:@/kitsune?host=/tmp/pgdata}"

(cd "$ROOT/backend" && PYTHONPATH=. uvicorn app.main:app --reload --port 8000) &
API_PID=$!
(cd "$ROOT/frontend" && npm run dev) &
WEB_PID=$!

trap 'kill $API_PID $WEB_PID 2>/dev/null' INT TERM
wait
