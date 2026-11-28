#!/bin/sh
# Run the demo without Docker: the API that reads the store (demo/api.py) and
# the page (demo/web), until Ctrl-C.
#
#   scripts/demo.sh
#
#   GLOFAS_EWDS_PORT       the port of the page (default 3008)
#   GLOFAS_EWDS_API_PORT   the port of the API (default 8008)
#   GLOFAS_EWDS_PLACE      the id of the place the page opens on (default faenza)
#   DATA_ROOT              the data root: the store is $DATA_ROOT/glofas-ewds (default ./data)
#
# It needs uv and Node 20 or later, and a store: run `make data` first.
set -eu
cd "$(dirname "$0")/.."

PORT="${GLOFAS_EWDS_PORT:-3008}"
API_PORT="${GLOFAS_EWDS_API_PORT:-8008}"
export DATA_ROOT="${DATA_ROOT:-$PWD/data}"
export GLOFAS_EWDS_PLACE="${GLOFAS_EWDS_PLACE:-faenza}"

if ! command -v npm >/dev/null 2>&1; then
    echo "Node is not installed (https://nodejs.org/). Or use Docker: docker compose up" >&2
    exit 1
fi
[ -d demo/web/node_modules ] || (cd demo/web && npm install --no-audit --no-fund)
[ -d "$DATA_ROOT/glofas-ewds/places" ] || sh scripts/fetch-data.sh

uv run --all-extras --group demo uvicorn --app-dir demo api:app --port "$API_PORT" &
API=$!
trap 'kill "$API" 2>/dev/null' EXIT INT TERM

echo "The demo: http://localhost:$PORT"
cd demo/web
GLOFAS_EWDS_API="http://127.0.0.1:$API_PORT" npm run dev -- --port "$PORT"
