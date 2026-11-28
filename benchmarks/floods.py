"""Does GloFAS hold the floods we know? 41 Italian floods since 1997, on the right cell.

    uv run python -m benchmarks.floods            # the table: no key, no network
    uv run python -m benchmarks.floods --check    # fail if the results moved
    uv run python -m benchmarks.floods --write    # accept the results as the new ones

**The question.** For each flood (``floods.toml``): on the river cell nearest
the place, did the GloFAS 4 discharge reach the official 2-year flow of that
cell on one of the days of the flood? If it did, the flood is **seen**: an
alert built on the model's own thresholds would have had something to fire
on. If it did not, no threshold, ratio or percentile can find it, because it
is not in the data.

**What it measures, and what it does not.** The discharge is the
**reanalysis**: the model run on the weather as it was later known. It is the
most the model can hold of an event, so a flood missing here is missing for
good. It is *not* a test of the forecasts issued in those days, which needs
the archive of past forecasts (``cems-glofas-reforecast``). A flood seen here
may still have been forecast late, or not at all.

**The data** (``floods.json``, recorded by ``benchmarks/fetch.py``): the river
cell found by :func:`glofas_ewds.rivers.nearest_river`, its thresholds from
the ECMWF files, and the daily discharge around the flood from Open-Meteo.

**The result** is counted by the size of the river
(:func:`glofas_ewds.trust.size_class`) and by the kind of flood, and it is
what :data:`glofas_ewds.trust.KNOWN_FLOODS` quotes. ``--check`` fails if the
two differ, so the library cannot quote a record the benchmark does not hold.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

from glofas_ewds import KNOWN_FLOODS, flood_label
from glofas_ewds.trust import size_class

HERE = Path(__file__).parent
RECORDED = HERE / "floods.json"
RESULTS = HERE / "results.json"
SIZES = ("large", "medium", "small", "none")
KINDS = ("long", "flash")


def judge(flood: dict[str, Any]) -> dict[str, Any]:
    """One flood: the peak of its days, against the thresholds of its cell."""
    thresholds = {int(y): t for y, t in flood["thresholds_m3s"].items()}
    two_year = thresholds.get(2)
    start, end = date.fromisoformat(flood["start"]), date.fromisoformat(flood["end"])
    inside = {d: v for d, v in flood["days"].items() if start <= date.fromisoformat(d) <= end}
    out: dict[str, Any] = {
        "id": flood["id"],
        "river": flood["river"],
        "place": flood["place"],
        "kind": flood["kind"],
        "size": size_class(two_year),
        "two_year_flow_m3s": None if two_year is None else round(two_year, 1),
        "peak_m3s": None,
        "peak_day": None,
        "ratio_to_two_year": None,
        "return_period_years": None,
        "seen": False,
    }
    if two_year is None or not inside:
        return out
    day = max(inside, key=lambda d: inside[d])
    peak = inside[day]
    label = flood_label(peak / two_year, two_year, thresholds)
    return out | {
        "peak_m3s": round(peak, 1),
        "peak_day": day,
        "ratio_to_two_year": round(peak / two_year, 2),
        "return_period_years": None if label is None else label.years,
        "seen": label is not None and label.years is not None,
    }


def results() -> dict[str, Any]:
    floods = [judge(f) for f in json.loads(RECORDED.read_text())["floods"]]
    counts = {
        size: {
            kind: [
                sum(f["seen"] for f in floods if f["size"] == size and f["kind"] == kind),
                sum(1 for f in floods if f["size"] == size and f["kind"] == kind),
            ]
            for kind in KINDS
        }
        for size in SIZES
    }
    by_kind = {
        kind: [sum(counts[s][kind][0] for s in SIZES), sum(counts[s][kind][1] for s in SIZES)]
        for kind in KINDS
    }
    return {"seen_of_known": counts, "by_kind": by_kind, "floods": floods}


def table(found: dict[str, Any]) -> str:
    lines = [
        "| Flood | Kind | River size | 2-year flow | Peak in the model | Peak / 2-year | Seen |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    for f in found["floods"]:
        peak = "-" if f["peak_m3s"] is None else f"{f['peak_m3s']} on {f['peak_day']}"
        ratio = "-" if f["ratio_to_two_year"] is None else f"{f['ratio_to_two_year']:.2f}"
        seen = "yes" if f["seen"] else "no"
        lines.append(
            f"| {f['river']} at {f['place']} | {f['kind']} | {f['size']} "
            f"| {f['two_year_flow_m3s'] or '-'} | {peak} | {ratio} | {seen} |"
        )
    lines += [
        "",
        "| River size | Long rain: seen of known | Flash floods: seen of known |",
        "|---|---|---|",
    ]
    for size in SIZES:
        cells = [f"{s} of {k}" if k else "-" for s, k in found["seen_of_known"][size].values()]
        lines.append(f"| {size} | {cells[0]} | {cells[1]} |")
    total = [f"{s} of {k}" for s, k in found["by_kind"].values()]
    lines.append(f"| all | {total[0]} | {total[1]} |")
    return "\n".join(lines)


def faults(found: dict[str, Any]) -> list[str]:
    """What goes against the accepted results, and against what the library quotes."""
    out: list[str] = []
    if not RESULTS.exists():
        return [f"no {RESULTS.name}: run with --write"]
    if json.loads(RESULTS.read_text()) != found:
        out.append(f"the results differ from {RESULTS.name}: run with --write if that is meant")
    for size, kinds in KNOWN_FLOODS.items():
        for kind, quoted in kinds.items():
            measured = tuple(found["seen_of_known"][size][kind])
            if tuple(quoted) != measured:
                out.append(
                    f"glofas_ewds.trust.KNOWN_FLOODS[{size!r}][{kind!r}] is {tuple(quoted)}, "
                    f"the benchmark measures {measured}"
                )
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if the results moved")
    parser.add_argument("--write", action="store_true", help="accept the results")
    args = parser.parse_args(argv)
    found = results()
    print(table(found))
    if args.write:
        RESULTS.write_text(json.dumps(found, indent=1, ensure_ascii=False) + "\n")
        print(f"\nWritten to {RESULTS.name}")
    if args.check:
        wrong = faults(found)
        for line in wrong:
            print(f"FAULT: {line}", file=sys.stderr)
        return 1 if wrong else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
