#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

trap 'kill 0' EXIT
(cd backend && ./\.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000) &
(cd frontend && npm run dev -- --host) &
wait
