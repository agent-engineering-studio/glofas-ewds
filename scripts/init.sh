#!/bin/sh
# Set up glofas-ewds on this machine, without Docker: install it with every
# extra, install the page of the demo, download the data of the demo, say
# what to do next.
#
#   scripts/init.sh
#
# It needs uv (https://docs.astral.sh/uv/), which also installs Python, and
# Node 20 or later for the page of the demo.
set -eu
cd "$(dirname "$0")/.."

if ! command -v uv >/dev/null 2>&1; then
    echo "uv is not installed. Install it with" >&2
    echo "    curl -LsSf https://astral.sh/uv/install.sh | sh" >&2
    echo "or use Docker instead: docker compose up" >&2
    exit 1
fi

echo "Installing glofas-ewds with every extra, and what the demo and the notebooks need"
uv sync --all-extras --group demo --group examples

if command -v npm >/dev/null 2>&1; then
    echo "Installing the page of the demo"
    (cd demo/web && npm install --no-audit --no-fund)
else
    echo "warning: Node is not installed: everything works but 'make demo'" >&2
fi

sh scripts/fetch-data.sh

cat <<'NEXT'

Ready. Now:

    make demo                              the demo, on http://localhost:3008
    uv run glofas-ewds --help              the command line
    uv run glofas-ewds facts faenza --data data/glofas-ewds
    uv run python                          then: import glofas_ewds

NEXT
