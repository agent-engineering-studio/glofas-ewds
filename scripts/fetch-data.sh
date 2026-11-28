#!/bin/sh
# Fill the store the demo reads: put the six places of demo/places in it
# (their river cell and official thresholds are already found), then download
# their history and newest forecast from Open-Meteo. No key, a few seconds.
#
#   scripts/fetch-data.sh
#
#   DATA_ROOT         the root shared with Limen and the other libraries: the
#                     store is $DATA_ROOT/glofas-ewds (default: ./data)
#   GLOFAS_EWDS_RUN   what to run the command with (default: uv; empty inside Docker)
#
# Safe to run again: a place already in the store is kept, and only the days
# and the run that are missing are asked for. A download that fails is a
# warning, not an error: the page then says the data are old, or missing.
#
# Your own places: `glofas-ewds init --place "Name,lon,lat"` finds their river
# on the official threshold files (about 520 MB, downloaded once).
set -u
cd "$(dirname "$0")/.."

ROOT="${DATA_ROOT:-$PWD/data}"
STORE="$ROOT/glofas-ewds"
RUN="${GLOFAS_EWDS_RUN-uv run}"

mkdir -p "$STORE/places"
for seed in demo/places/*.json; do
    [ -e "$STORE/places/$(basename "$seed")" ] || cp "$seed" "$STORE/places/"
done

echo "History and forecast of the places in $STORE"
$RUN glofas-ewds update --data "$STORE" ||
    echo "warning: the data were not downloaded; run this script again later" >&2

echo "Done."
