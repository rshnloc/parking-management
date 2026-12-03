#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Starting StrataPark Multi-Floor Parking Management (No Docker)..."

if [ ! -d "$ROOT_DIR/backend/.venv" ]; then
  echo "Creating Python virtual environment..."
  python3 -m venv "$ROOT_DIR/backend/.venv"
  "$ROOT_DIR/backend/.venv/bin/pip" install -r "$ROOT_DIR/backend/requirements.txt"
fi

if [ ! -d "$ROOT_DIR/frontend/node_modules" ]; then
  echo "Installing frontend dependencies..."
  (cd "$ROOT_DIR/frontend" && npm install)
fi

cleanup() {
  echo ""
  echo "Shutting down StrataPark..."
  kill "${BACKEND_PID:-}" "${FRONTEND_PID:-}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "Launching FastAPI backend on http://127.0.0.1:8000 ..."
(cd "$ROOT_DIR/backend" && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload) &
BACKEND_PID=$!

echo "Launching React Vite frontend on http://127.0.0.1:5173 ..."
(cd "$ROOT_DIR/frontend" && npm run dev -- --host 127.0.0.1 --port 5173) &
FRONTEND_PID=$!

echo "StrataPark ready:"
echo "  Frontend UI: http://127.0.0.1:5173"
echo "  Backend API: http://127.0.0.1:8000/docs"
wait
