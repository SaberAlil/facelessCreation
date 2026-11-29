#!/usr/bin/env bash
# Start the Faceless Studio backend (port 8000) and dashboard (port 4200) together.
# Ctrl+C stops both. Usage: make run   (or: bash scripts/run.sh)
set -euo pipefail
set -m  # each background job gets its own process group, so Ctrl+C stops its children too

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VENV="${VENV:-$HOME/.venvs/app}"

for port in 8000 4200; do
  if (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null; then
    echo "Port $port is already in use: stop the other backend/frontend first." >&2
    exit 1
  fi
done

# shellcheck disable=SC1091
source "$VENV/bin/activate"
if [ ! -d "$ROOT/frontend/node_modules" ]; then
  echo "Installing frontend packages (first run only)…"
  (cd "$ROOT/frontend" && npm ci)
fi

pids=()
stop() {
  trap - INT TERM EXIT
  echo; echo "Stopping…"
  for pid in "${pids[@]}"; do kill -- "-$pid" 2>/dev/null || true; done
  wait 2>/dev/null || true
}
trap stop INT TERM EXIT

(cd "$ROOT/backend" && exec uvicorn faceless_studio.api:app --host 127.0.0.1 --port 8000 \
  2>&1 | sed -u 's/^/[backend]  /') &
pids+=($!)
(cd "$ROOT/frontend" && exec npx ng serve --host 127.0.0.1 --port 4200 \
  2>&1 | sed -u 's/^/[frontend] /') &
pids+=($!)

echo "Backend:   http://127.0.0.1:8000"
echo "Dashboard: http://localhost:4200  (ready when [frontend] says 'Local:')"
echo "Press Ctrl+C to stop both."
# If either one exits (crash, port problem), stop the other one too
wait -n
