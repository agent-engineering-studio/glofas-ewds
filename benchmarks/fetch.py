"""Record the data of the flood benchmark: ``floods.json``, from the real sources.

    uv run python -m benchmarks.fetch [--data data/glofas-ewds]

For every flood of ``floods.toml``: the river cell nearest the place and its
official 2-, 5- and 20-year flows (the ECMWF threshold files, downloaded into
the data folder if they are not there: about 520 MB), and the daily GloFAS 4
reanalysis of that cell from ten days before the flood to ten days after
(Open-Meteo, ``consolidated_v4``: no key). About three Open-Meteo calls per
flood.

``floods.json`` is committed, so ``benchmarks/floods.py`` runs with no
network. Run this again only to add a flood or to follow a new version of
the model; the numbers of floods already recorded should not move.
"""

from __future__ import annotations

import argparse
import json
import time
import tomllib
from datetime import timedelta
from pathlib import Path
from typing import Any

from glofas_ewds import local, openmeteo
from glofas_ewds.errors import GlofasEwdsError

HERE = Path(__file__).parent
CASES = HERE / "floods.toml"
RECORDED = HERE / "floods.json"
#: Days recorded before and after each flood.
MARGIN = timedelta(days=10)


def record(case: dict[str, Any], files: dict[int, Path]) -> dict[str, Any]:
    place = local.locate(
        case["place"], case["lon"], case["lat"], files, radius_km=case["radius_km"]
    )
    out: dict[str, Any] = {
        **{k: case[k] for k in ("id", "river", "place", "lon", "lat", "kind", "radius_km", "what")},
        "start": case["start"].isoformat(),
        "end": case["end"].isoformat(),
        "river_cell": None,
        "distance_km": None,
        "own_cell_flow_m3s": None,
        "thresholds_m3s": {},
        "days": {},
    }
    node = place.node
    if place.river is None or node is None:
        return out
    url = openmeteo.flood_url(
        [node], model=openmeteo.CONSOLIDATED, start=case["start"] - MARGIN, end=case["end"] + MARGIN
    )
    for attempt in range(6):
        try:
            days = openmeteo.parse_daily(openmeteo.fetch(url, timeout=40), [node])[node]
            break
        except GlofasEwdsError:
            if attempt == 5:
                raise
            time.sleep(4)
    return out | {
        "river_cell": list(place.river.cell),
        "distance_km": round(place.river.distance_km, 2),
        "own_cell_flow_m3s": place.river.own_size,
        "thresholds_m3s": {str(y): t for y, t in sorted(place.thresholds.items())},
        "days": {d.isoformat(): v for d, v in sorted(days.items())},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, default=Path("data/glofas-ewds"))
    args = parser.parse_args()
    files = local.download_thresholds(args.data)
    cases = tomllib.loads(CASES.read_text())["flood"]
    recorded = []
    for case in cases:
        recorded.append(record(case, files))
        print(case["id"], recorded[-1]["river_cell"])
        time.sleep(0.4)
    about = (
        "Known Italian floods and what GloFAS 4 holds of them: see benchmarks/floods.py. "
        "Discharge: GloFAS, Copernicus Emergency Management Service, served by Open-Meteo "
        "(consolidated_v4). Thresholds: GloFAS v4 flood thresholds, ECMWF."
    )
    RECORDED.write_text(
        json.dumps({"about": about, "floods": recorded}, indent=1, ensure_ascii=False) + "\n"
    )
    print(f"{len(recorded)} floods recorded in {RECORDED}")


if __name__ == "__main__":
    main()
