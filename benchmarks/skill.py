"""How much is a GloFAS forecast worth, 1 to 7 days ahead, on Italian rivers?

    uv run python -m benchmarks.skill fetch --year 2014 [--months 10-12]   # EWDS key
    uv run python -m benchmarks.skill score            # the table: no key, no network
    uv run python -m benchmarks.skill score --write    # accept it as skill.json
    uv run python -m benchmarks.skill score --check    # fail if it moved

**The question.** :mod:`benchmarks.floods` asks whether the GloFAS
*reanalysis* holds 41 known floods. This asks what the *forecast* knew in
advance. On the 32 river cells of those floods, every reforecast of GloFAS 4
(``cems-glofas-reforecast``: twice a week from 2003 to 2023, 11 members, the
model run again on the weather forecasts of the time) gives, for each day
ahead, the share of members at or above the official 2-year flow of the cell.
That probability is scored against the reanalysis of the same day
(:mod:`glofas_ewds.skill`: hit rate, false alarm ratio, Brier score, the
reliability diagram), by lead time and by the size of the river
(:func:`glofas_ewds.trust.size_class`, the 2-year flow: the classes
:func:`glofas_ewds.trust.trust` already uses, so the two can be read side by
side). Then, for the known floods inside those years: the highest probability
any run gave on the days of the flood, at each lead time.

**What it measures, and what it does not.** "Happened" is the reanalysis
reaching the 2-year flow: the model's own river. A flash flood the reanalysis
misses is no event here (see :mod:`benchmarks.floods` for those), so this is
how well the forecast foresees the model, the most it can do. The floods are
the observed ones of ``floods.toml`` (the public chronicles); this library
does not read the Copernicus EMS activations (that is copernicus-ems, a
sister library).

**The data.** ``fetch`` asks the EWDS, one month of one year at a time, for
the control and perturbed reforecasts (lead 1-7 days) over the box of the 32
cells, and for the reanalysis of the same days; it keeps, per cell and run,
the probability of reaching the 2-, 5- and 20-year flows at each lead time,
and the reanalysis of each day, in a small JSON shard
(``<data>/reforecast-skill/<year>-<month>.json``), and deletes the NetCDF
files. A shard already there is not asked again. The whole period is about
500 EWDS requests: ``.github/workflows/skill.yml`` spreads it over jobs.
``score`` reads the shards and writes ``skill.json``.
"""

from __future__ import annotations

import argparse
import calendar
import json
import sys
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from glofas_ewds import local
from glofas_ewds.cells import point_for_cell
from glofas_ewds.download import Retriever, download_history, download_reforecast
from glofas_ewds.ensemble import exceedance_by_lead
from glofas_ewds.request import FORECAST_DAYS, REFORECAST_DATASET, REFORECAST_YEARS, Area
from glofas_ewds.skill import WARN_AT, by_lead
from glofas_ewds.trust import size_class

HERE = Path(__file__).parent
RECORDED = HERE / "floods.json"
RESULTS = HERE / "skill.json"
SIZES = ("large", "medium", "small")
KINDS = ("long", "flash")
PERIODS = ("2", "5", "20")
#: Where the EWDS says which days of a month have a reforecast.
CONSTRAINTS = (
    f"https://ewds.climate.copernicus.eu/api/retrieve/v1/processes/{REFORECAST_DATASET}/constraints"
)


# --- the cells ------------------------------------------------------------------


def cells(floods: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """The river cells of the floods: ``{id: {cell, node, thresholds, size}}``.

    The id is the cell, ``"lon,lat"``; floods on the same cell share it.
    """
    out: dict[str, dict[str, Any]] = {}
    for flood in floods:
        if not flood.get("river_cell") or "2" not in flood["thresholds_m3s"]:
            continue
        lon, lat = flood["river_cell"]
        key = f"{lon:.3f},{lat:.3f}"
        thresholds = {y: float(t) for y, t in flood["thresholds_m3s"].items()}
        out.setdefault(
            key,
            {
                "cell": (lon, lat),
                "node": tuple(point_for_cell((lon, lat))),
                "thresholds": thresholds,
                "size": size_class(thresholds["2"]),
            },
        )
    return out


def area(found: Mapping[str, Mapping[str, Any]], margin: float = 0.1) -> Area:
    """North, west, south, east around the cells, with ``margin`` degrees."""
    lons = [c["cell"][0] for c in found.values()]
    lats = [c["cell"][1] for c in found.values()]
    return (
        round(max(lats) + margin, 3),
        round(min(lons) - margin, 3),
        round(min(lats) - margin, 3),
        round(max(lons) + margin, 3),
    )


# --- fetch ----------------------------------------------------------------------


def run_days(year: int, month: int, offered: Iterable[str]) -> list[str]:
    """The days the EWDS offers for a month that exist in ``year`` (no 29 February 2003)."""
    last = calendar.monthrange(year, month)[1]
    return sorted({d for d in offered if 1 <= int(d) <= last})


def offered_days(month: int) -> list[str]:  # pragma: no cover - network
    """The ``hday`` values the EWDS offers for ``month`` (its public constraints)."""
    import httpx
    from limen_common.http import send_sync

    body = {
        "inputs": {
            "system_version": ["version_4_0"],
            "hydrological_model": ["lisflood"],
            "hmonth": [f"{month:02d}"],
        }
    }
    with httpx.Client(timeout=60) as client:
        answer = send_sync(client, "POST", CONSTRAINTS, json=body)
    answer.raise_for_status()
    days: list[str] = answer.json()["hday"]
    return days


def shard(
    found: Mapping[str, Mapping[str, Any]],
    runs: Mapping[str, Mapping[date, Any]],
    history: Mapping[str, Mapping[date, float]],
) -> dict[str, Any]:
    """What a month keeps: per cell, the probabilities of each run and the reanalysis.

    ``runs`` is ``{cell id: {run: members (member, lead)}}``, the control
    first; ``history`` is ``{cell id: {day: m³/s}}``.
    """
    out: dict[str, Any] = {}
    for key, cell in found.items():
        probabilities: dict[str, Any] = {}
        for run, members in sorted(runs.get(key, {}).items()):
            row: dict[str, Any] = {"members": len(members)}
            for years in PERIODS:
                shares = exceedance_by_lead(members, cell["thresholds"].get(years))
                row[years] = (
                    None
                    if shares is None
                    else [None if s != s else round(s, 4) for s in shares]  # NaN: no member
                )
            probabilities[run.isoformat()] = row
        days = {d.isoformat(): round(v, 2) for d, v in sorted(history.get(key, {}).items())}
        if probabilities or days:
            out[key] = {"runs": probabilities, "days": days}
    return out


def fetch_month(
    year: int,
    month: int,
    found: Mapping[str, Mapping[str, Any]],
    folder: Path,
    *,
    client: Retriever,
    offered: Sequence[str],
    keep: bool = False,
) -> dict[str, Any]:
    """One month of one year: download, reduce to a shard, delete the files."""
    from glofas_ewds.glofas import discharge_by_day, reforecast_members

    days = run_days(year, month, offered)
    box = area(found)
    nodes = {key: c["node"] for key, c in found.items()}
    runs: dict[str, dict[date, Any]] = {}
    files: list[Path] = []
    if days:
        for ensemble in (False, True):  # the control first: member 0
            path = download_reforecast(
                folder, year, month, days, client=client, area=box, ensemble=ensemble
            )
            files.append(path)
            read = reforecast_members(path, list(nodes.values()))
            for key, node in nodes.items():
                for run, values in read.get(node, {}).items():
                    runs.setdefault(key, {}).setdefault(run, []).extend(values.tolist())
    start = date(year, month, 1)
    end = date(year, month, calendar.monthrange(year, month)[1]) + timedelta(days=FORECAST_DAYS)
    history = download_history(folder, start, end, client=client, area=box)
    files += history
    by_node = discharge_by_day(history, list(nodes.values()), start=start, end=end)
    out = shard(found, runs, {k: by_node.get(n, {}) for k, n in nodes.items()})
    if not keep:
        for path in files:
            path.unlink(missing_ok=True)
    return out


# --- score ----------------------------------------------------------------------


def load(folder: Path) -> dict[str, Any]:
    """Every shard in ``folder``, merged: ``{cell id: {"runs": ..., "days": ...}}``."""
    merged: dict[str, Any] = {}
    for path in sorted(folder.glob("*.json")):
        for key, part in json.loads(path.read_text()).items():
            into = merged.setdefault(key, {"runs": {}, "days": {}})
            into["runs"].update(part["runs"])
            into["days"].update(part["days"])
    return merged


def scored(
    found: Mapping[str, Mapping[str, Any]], data: Mapping[str, Any], years: str = "2"
) -> dict[str, list[tuple[int, float, bool]]]:
    """``{size: [(lead, probability, happened)]}``, and ``"all"``."""
    out: dict[str, list[tuple[int, float, bool]]] = {size: [] for size in (*SIZES, "all")}
    for key, part in data.items():
        cell = found.get(key)
        threshold = None if cell is None else cell["thresholds"].get(years)
        if cell is None or threshold is None:
            continue
        for run_iso, row in part["runs"].items():
            run = date.fromisoformat(run_iso)
            for k, p in enumerate(row.get(years) or []):
                seen = part["days"].get((run + timedelta(days=k)).isoformat())
                if p is None or seen is None:
                    continue
                pair = (k + 1, float(p), seen >= threshold)
                out[cell["size"]].append(pair)
                out["all"].append(pair)
    return out


def flood_warnings(
    floods: Sequence[Mapping[str, Any]], data: Mapping[str, Any], *, warn_at: float = WARN_AT
) -> list[dict[str, Any]]:
    """For each known flood with reforecasts: the highest probability at each lead.

    At lead ``L`` days, a run of the day ``d - (L - 1)`` forecasts the flood
    day ``d``; runs are twice a week, so not every lead has one. ``None``: no
    run at that lead.
    """
    out: list[dict[str, Any]] = []
    for flood in floods:
        if not flood.get("river_cell"):
            continue
        lon, lat = flood["river_cell"]
        part = data.get(f"{lon:.3f},{lat:.3f}")
        if part is None:
            continue
        start, end = date.fromisoformat(flood["start"]), date.fromisoformat(flood["end"])
        best: dict[int, float | None] = {}
        for lead in range(1, FORECAST_DAYS + 1):
            found: list[float] = []
            day = start
            while day <= end:
                row = part["runs"].get((day - timedelta(days=lead - 1)).isoformat())
                probabilities = None if row is None else row.get("2")
                if probabilities and lead <= len(probabilities):
                    p = probabilities[lead - 1]
                    if p is not None:
                        found.append(float(p))
                day += timedelta(days=1)
            best[lead] = max(found) if found else None
        if all(v is None for v in best.values()):
            continue
        two_year = flood["thresholds_m3s"].get("2")
        out.append(
            {
                "id": flood["id"],
                "kind": flood["kind"],
                "size": size_class(two_year),
                "best_probability": {str(k): v for k, v in best.items()},
                "warned": {str(k): None if v is None else v >= warn_at for k, v in best.items()},
            }
        )
    return out


def results(found: Mapping[str, Mapping[str, Any]], data: Mapping[str, Any], floods: Any) -> Any:
    pairs = scored(found, data)
    runs = {r for part in data.values() for r in part["runs"]}
    warnings = flood_warnings(floods, data)
    return {
        "about": (
            "GloFAS 4 reforecasts (cems-glofas-reforecast, 11 members) on the river cells "
            "of the known floods, against the GloFAS 4 reanalysis, the official 2-year flow "
            f"of each cell as threshold, a warning from a probability of {WARN_AT}"
        ),
        "cells": len(data),
        "runs": len(runs),
        "first_run": min(runs) if runs else None,
        "last_run": max(runs) if runs else None,
        "by_size": {
            size: {str(lead): s.as_dict() for lead, s in by_lead(p).items()}
            for size, p in pairs.items()
        },
        "floods": warnings,
        "floods_warned": {
            kind: {
                str(lead): [
                    sum(1 for f in warnings if f["kind"] == kind and f["warned"][str(lead)]),
                    sum(
                        1
                        for f in warnings
                        if f["kind"] == kind and f["warned"][str(lead)] is not None
                    ),
                ]
                for lead in range(1, FORECAST_DAYS + 1)
            }
            for kind in KINDS
        },
    }


def _f(value: float | None) -> str:
    return "-" if value is None else f"{value:.2f}"


def table(found: Mapping[str, Any]) -> str:
    lines = [
        f"{found['cells']} cells, {found['runs']} runs from {found['first_run']} "
        f"to {found['last_run']}.",
        "",
        "| River size | Lead (days) | Forecasts | Events | Hit rate | False alarms | "
        "Brier | Brier skill |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for size in (*SIZES, "all"):
        for lead, s in found["by_size"][size].items():
            lines.append(
                f"| {size} | {lead} | {s['forecasts']} | {s['events']} | {_f(s['hit_rate'])} "
                f"| {_f(s['false_alarm_ratio'])} | {_f(s['brier'])} | {_f(s['brier_skill'])} |"
            )
    lines += ["", "| Known floods | " + " | ".join(f"{k} d" for k in range(1, 8)) + " |"]
    lines.append("|---|" + "---:|" * FORECAST_DAYS)
    for kind, leads in found["floods_warned"].items():
        cells_ = [f"{w} of {n}" if n else "-" for w, n in leads.values()]
        lines.append(f"| {kind}: warned of those with a run | " + " | ".join(cells_) + " |")
    return "\n".join(lines)


# --- the command line -------------------------------------------------------------


def _months(text: str) -> list[int]:
    first, _, last = text.partition("-")
    months = list(range(int(first), int(last or first) + 1))
    if not months or not all(1 <= m <= 12 for m in months):
        raise argparse.ArgumentTypeError(f"months are 1-12, got {text}")
    return months


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m benchmarks.skill", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("fetch", help="download a year of reforecasts (EWDS key)")
    fetch.add_argument("--year", type=int, required=True)
    fetch.add_argument("--months", type=_months, default=list(range(1, 13)))
    fetch.add_argument("--data", type=Path, default=None)
    fetch.add_argument("--keep", action="store_true", help="keep the NetCDF files")
    score = commands.add_parser("score", help="the table, from the shards")
    score.add_argument("--data", type=Path, default=None)
    what = score.add_mutually_exclusive_group()
    what.add_argument("--write", action="store_true")
    what.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    floods = json.loads(RECORDED.read_text())["floods"]
    found = cells(floods)
    shards = local.data_folder(args.data) / "reforecast-skill"
    if args.command == "fetch":  # pragma: no cover - EWDS
        first, last = REFORECAST_YEARS
        if not first <= args.year <= last:
            parser.error(f"reforecasts are from {first} to {last}")
        from glofas_ewds.client import cdsapi_client

        client = cdsapi_client()
        shards.mkdir(parents=True, exist_ok=True)
        for month in args.months:
            target = shards / f"{args.year}-{month:02d}.json"
            if target.exists():
                continue
            part = fetch_month(
                args.year,
                month,
                found,
                shards / "files",
                client=client,
                offered=offered_days(month),
                keep=args.keep,
            )
            target.write_text(json.dumps(part, separators=(",", ":")))
            print(f"{target.name}: {sum(len(p['runs']) for p in part.values())} cell runs")
        return 0

    data = load(shards)
    if not data:
        print(f"no shards in {shards}: run `fetch` first (or download the skill.yml artifacts)")
        return 1
    found_results = results(found, data, floods)
    print(table(found_results))
    if args.write:
        RESULTS.write_text(json.dumps(found_results, indent=1, ensure_ascii=False) + "\n")
    if args.check:
        now = json.loads(json.dumps(found_results))
        if not RESULTS.exists() or json.loads(RESULTS.read_text()) != now:
            print(f"the results differ from {RESULTS.name}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
