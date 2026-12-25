#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is required. Install Python 3.11+ first." >&2
  exit 1
fi
if ! command -v npm >/dev/null 2>&1; then
  echo "Node.js/npm is required. Install Node.js 20+ first." >&2
  exit 1
fi

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
alembic -c backend/alembic.ini upgrade head

npm --prefix frontend install --no-package-lock

BACKEND_PID=""
FRONTEND_PID=""
cleanup() {
  [[ -n "$BACKEND_PID" ]] && kill "$BACKEND_PID" 2>/dev/null || true
  [[ -n "$FRONTEND_PID" ]] && kill "$FRONTEND_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo ""
echo "Avyra local workspace is starting:"
echo "  Frontend: http://127.0.0.1:5173"
echo "  API:      http://127.0.0.1:8000"
echo "  API docs: http://127.0.0.1:8000/docs"
echo ""

uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000 &
BACKEND_PID=$!

npm --prefix frontend run dev -- --host 127.0.0.1 &
FRONTEND_PID=$!

# Stop the companion process and report a failure when either server exits.
set +e
wait -n "$BACKEND_PID" "$FRONTEND_PID"
SERVER_EXIT=$?
set -e
if (( SERVER_EXIT != 0 )); then
  echo "Avyra stopped because a server exited (status $SERVER_EXIT). Check its log above, then restart ./dev.sh." >&2
else
  echo "An Avyra server stopped. Restart ./dev.sh to reconnect." >&2
fi
exit "$SERVER_EXIT"
