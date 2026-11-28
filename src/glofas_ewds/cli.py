"""The ``glofas-ewds`` command.

* ``glofas-ewds thresholds``: download the official GloFAS v4 threshold files
  (three files, about 520 MB, once; no account).
* ``glofas-ewds init --place "Faenza,11.88,44.29"``: find the river of each
  place, read its thresholds, download its history and forecast, and write
  the place to the store. ``--places file.csv`` reads ``name,lon,lat[,radius_km]``
  lines. Safe to run again: it adds what is missing.
* ``glofas-ewds update``: the newest forecast, and the days of history since
  the last one, for every place of the store. This is what to schedule.
* ``glofas-ewds places``: the places of the store and how old their data are.
* ``glofas-ewds facts faenza``: the facts of a place as JSON
  (``--about river``, ``discharge``, ``forecast`` or ``summary``).
* ``glofas-ewds find 11.88 44.29``: the river cell nearest a point, its
  thresholds and how far to trust it, without storing anything.
* ``glofas-ewds check text.md facts.json``: are all the numbers of a text in
  the facts? For a text written, or rewritten, by someone else.
* ``glofas-ewds mcp``: the MCP server on standard input and output;
  ``--http`` serves it on a port (:mod:`glofas_ewds.mcp_server`).

``--source open-meteo`` (the default) needs no key. ``--source ewds`` asks
Copernicus itself: it needs the ``ewds`` extra, an EWDS key (``~/.cdsapirc``
or ``CDSAPI_URL`` and ``CDSAPI_KEY``) with the GloFAS licences accepted, and
minutes of queue. The store is ``--data``, else ``$DATA_ROOT/glofas-ewds``,
else ``~/.cache/glofas-ewds``.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import sys
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from glofas_ewds import local
from glofas_ewds.errors import GlofasEwdsError
from glofas_ewds.facts import Facts
from glofas_ewds.request import HISTORY_LATENCY_DAYS
from glofas_ewds.rivers import RIVER_RADIUS_KM
from glofas_ewds.store import Place, Store, slug
from glofas_ewds.text import check_text

ABOUT = ("summary", "river", "discharge", "forecast")
SOURCES = ("open-meteo", "ewds")

Spot = tuple[str, float, float, float | None]


def _spot(text: str) -> Spot:
    parts = [p.strip() for p in text.split(",")]
    try:
        name, lon, lat = parts[0], float(parts[1]), float(parts[2])
        radius = float(parts[3]) if len(parts) > 3 and parts[3] else None
    except (IndexError, ValueError):
        raise argparse.ArgumentTypeError(
            f"a place is NAME,LON,LAT[,RADIUS_KM] in degrees: {text!r}"
        ) from None
    if not name or not (-180 <= lon <= 180 and -60 <= lat <= 90):
        raise argparse.ArgumentTypeError(f"a place is NAME,LON,LAT in degrees: {text!r}")
    return name, lon, lat, radius


def _spots(path: Path) -> list[Spot]:
    """The places of a CSV file: ``name,lon,lat[,radius_km]``, a header line allowed."""
    found: list[Spot] = []
    with path.open(newline="") as lines:
        for row in csv.reader(lines):
            if not row or row[0].lstrip().startswith("#"):
                continue
            try:
                found.append(_spot(",".join(row)))
            except argparse.ArgumentTypeError:
                if found or row[0].strip().lower() != "name":
                    raise GlofasEwdsError(f"{path.name}: not a place: {','.join(row)}") from None
    return found


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="glofas-ewds",
        description="GloFAS river discharge for your places: the right cell, its own "
        "history, the forecast peak and how far to trust it.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    def data(command: argparse.ArgumentParser) -> None:
        command.add_argument("--data", type=Path, help="the data folder (see --help of the tool)")

    thresholds = commands.add_parser("thresholds", help="download the official threshold files")
    data(thresholds)

    init = commands.add_parser("init", help="find the river of each place and download its data")
    data(init)
    init.add_argument("--place", type=_spot, action="append", default=[], metavar="NAME,LON,LAT")
    init.add_argument("--places", type=Path, help="a CSV file of name,lon,lat[,radius_km]")
    init.add_argument("--radius", type=float, default=RIVER_RADIUS_KM, help="km (default 10)")
    init.add_argument("--years", type=float, default=local.HISTORY_YEARS, help="of history")
    init.add_argument("--source", choices=SOURCES, default=SOURCES[0])

    update = commands.add_parser("update", help="the newest forecast and the missing days")
    data(update)
    update.add_argument("--source", choices=SOURCES, default=SOURCES[0])

    data(commands.add_parser("places", help="the places of the store and how old they are"))

    facts = commands.add_parser("facts", help="the facts of a place, as JSON")
    data(facts)
    facts.add_argument("place")
    facts.add_argument("--about", choices=ABOUT, default=ABOUT[0])

    find = commands.add_parser("find", help="the river cell nearest a point")
    data(find)
    find.add_argument("lon", type=float)
    find.add_argument("lat", type=float)
    find.add_argument("--radius", type=float, default=RIVER_RADIUS_KM, help="km (default 10)")

    check = commands.add_parser("check", help="are all the numbers of a text in the facts?")
    check.add_argument("text", type=Path)
    check.add_argument("facts", type=Path)

    mcp = commands.add_parser("mcp", help="serve the MCP tools")
    mcp.add_argument("--http", action="store_true", help="on a port instead of standard input")
    mcp.add_argument("--host", default="127.0.0.1")
    mcp.add_argument("--port", type=int, default=8773)
    return parser


def _show(value: Any) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False))


def _today() -> date:
    return datetime.now(UTC).date()


def _thresholds(args: argparse.Namespace) -> int:
    for years, path in local.download_thresholds(local.data_folder(args.data)).items():
        print(f"{years}-year flow: {path}")
    return 0


async def _from_ewds(folder: Path, places: Sequence[Place], years: float | None) -> dict[str, int]:
    """Download from the EWDS what the places miss, and read it into them."""
    from glofas_ewds.client import EwdsClient

    client = EwdsClient(folder / "ewds")
    today = _today()
    filled = {"history": 0, "forecast": 0}
    end = today - timedelta(days=HISTORY_LATENCY_DAYS)
    lasts = [max(p.history) for p in places if p.river is not None and p.history]
    if years is not None:
        start: date | None = today - timedelta(days=round(365.25 * years))
    else:
        start = min(lasts) + timedelta(days=1) if lasts else None
    if start is not None and start <= end:
        files = await client.history(start, end)
        filled |= {
            "history": local.fill_from_ewds_files(places, history=files, start=start, end=end)[
                "history"
            ]
        }
    saved = max((p.runs[-1].run for p in places if p.runs), default=None)
    found = await client.latest_forecast(today=today, latest_saved=saved)
    if found is not None:
        run, control = found
        members = [control]
        try:
            members.append(await client.ensemble(run))
        except Exception as exc:
            print(f"warning: no ensemble for {run}: {exc}", file=sys.stderr)
        filled |= {
            "forecast": local.fill_from_ewds_files(places, run=run, forecast=members)["forecast"]
        }
    return filled


def _fill(
    folder: Path, places: Sequence[Place], source: str, years: float | None
) -> dict[str, int]:
    if source == "ewds":
        return asyncio.run(_from_ewds(folder, places, years))
    return local.fill_from_open_meteo(places, years=years or local.HISTORY_YEARS)


def _report(places: Sequence[Place], filled: dict[str, int]) -> None:
    rivers = sum(p.river is not None for p in places)
    print(
        f"{len(places)} places, {rivers} with a river; history for {filled['history']}, "
        f"forecast for {filled['forecast']}"
    )
    for place in places:
        if place.river is None:
            print(f"  {place.id}: no river that GloFAS models within reach")
        else:
            print(
                f"  {place.id}: river cell {place.river.cell[0]}, {place.river.cell[1]} "
                f"at {place.river.distance_km:.1f} km, 2-year flow {place.river.size:.1f} m³/s"
            )


def _init(args: argparse.Namespace) -> int:
    spots: list[Spot] = list(args.place)
    if args.places is not None:
        spots += _spots(args.places)
    if not spots:
        raise GlofasEwdsError('no place given: --place "Faenza,11.88,44.29" or --places file.csv')
    folder = local.data_folder(args.data)
    store = Store(folder)
    files = local.download_thresholds(folder)
    known = set(store.ids())
    places: list[Place] = []
    for name, lon, lat, radius in spots:
        if slug(name) in known:
            places.append(store.load(name))
        else:
            places.append(local.locate(name, lon, lat, files, radius_km=radius or args.radius))
    filled = _fill(folder, places, args.source, args.years)
    local.save_all(store, places)
    _report(places, filled)
    print(f"Stored in {folder}")
    return 0


def _update(args: argparse.Namespace) -> int:
    folder = local.data_folder(args.data)
    store = Store(folder)
    places = store.places()
    if not places:
        raise GlofasEwdsError(f"no place in {folder}: run `glofas-ewds init` first")
    filled = _fill(folder, places, args.source, None)
    local.save_all(store, places)
    _report(places, filled)
    return 0


def _places(args: argparse.Namespace) -> int:
    _show(Facts(Store(local.data_folder(args.data))).places())
    return 0


def _facts(args: argparse.Namespace) -> int:
    facts = Facts(Store(local.data_folder(args.data)))
    _show(getattr(facts, args.about)(args.place))
    return 0


def _find(args: argparse.Namespace) -> int:
    folder = local.data_folder(args.data)
    files = local.threshold_files(folder)
    missing = [p.name for p in files.values() if not p.exists()]
    if missing:
        raise GlofasEwdsError(
            f"no threshold files in {folder}: run `glofas-ewds thresholds` first ({missing[0]})"
        )
    place = local.locate("point", args.lon, args.lat, files, radius_km=args.radius)
    _show(Facts(Store(folder)).river_of(place))
    return 0


def _check(args: argparse.Namespace) -> int:
    unknown = check_text(args.text.read_text(), json.loads(args.facts.read_text()))
    if unknown:
        print(f"{len(unknown)} numbers of {args.text.name} are not in {args.facts.name}:")
        print("  " + ", ".join(unknown))
        return 1
    print(f"Every number of {args.text.name} is in {args.facts.name}.")
    return 0


def _mcp(args: argparse.Namespace) -> int:
    try:
        from glofas_ewds.mcp_server import run
    except ImportError as exc:
        raise GlofasEwdsError(f"{exc}: pip install 'glofas-ewds[mcp]'") from exc
    run(http=args.http, host=args.host, port=args.port)
    return 0


_COMMANDS = {
    "thresholds": _thresholds,
    "init": _init,
    "update": _update,
    "places": _places,
    "facts": _facts,
    "find": _find,
    "check": _check,
    "mcp": _mcp,
}


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command; 0 when it worked, 1 when the library refused, 2 on a bad argument."""
    args = _parser().parse_args(argv)
    try:
        return _COMMANDS[args.command](args)
    except (GlofasEwdsError, OSError, ValueError) as exc:
        print(f"glofas-ewds: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
