#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"

cleanup() {
  [[ -n "${BACKEND_PID:-}" ]] && kill "$BACKEND_PID" 2>/dev/null || true
  [[ -n "${FRONTEND_PID:-}" ]] && kill "$FRONTEND_PID" 2>/dev/null || true
}
trap cleanup INT TERM EXIT

echo "=============================================="
echo " Model Benchmarking Platform — Local Build"
echo "=============================================="

echo "Backend:  http://127.0.0.1:8000"
echo "API docs: http://127.0.0.1:8000/docs"
echo "Frontend: http://127.0.0.1:5173"
echo

(cd "$ROOT/backend" && ./run_local.sh) &
BACKEND_PID=$!

until curl -fsS http://127.0.0.1:8000/health >/dev/null 2>&1; do
  if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    echo "Backend failed to start." >&2
    exit 1
  fi
  sleep 1
done

echo "Backend is healthy. Starting frontend..."
(cd "$ROOT/frontend" && npm install && npm run dev -- --host 127.0.0.1) &
FRONTEND_PID=$!

wait "$BACKEND_PID" "$FRONTEND_PID"
