"""Fill the store: find the river of a place, download its thresholds, history and forecast.

This is where the I/O of the store is. Reading the threshold files and the
EWDS files needs the ``netcdf`` extra; the EWDS downloads need the ``ewds``
extra and an account; Open-Meteo needs neither.

* :func:`data_folder`: where the library keeps its data.
* :func:`download_thresholds`: the three official threshold files (about
  520 MB, once), from ECMWF, with no account.
* :func:`locate`: a place, its river cell and the thresholds of that cell.
* :func:`fill_from_open_meteo`: history and forecast of every place, with no key.
* :func:`fill_from_ewds_files`: the same from EWDS files you downloaded
  (:class:`~glofas_ewds.client.EwdsClient`): the source of record.

Two sources, one store. Open-Meteo is a third party that serves the same
GloFAS 4 numbers (checked against the EWDS every week, ``live.yml``), under
its own terms and attribution; its reanalysis starts on 1 January 1997, and
after 2024 its history is its archive of forecasts. The EWDS is Copernicus
itself, from 1979, and is what to use for anything you publish.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Final

from limen_common import data_dir
from limen_common.paths import env_name

from glofas_ewds import openmeteo
from glofas_ewds.cells import Node
from glofas_ewds.errors import GlofasEwdsError
from glofas_ewds.request import FORECAST_DAYS
from glofas_ewds.return_period import RETURN_PERIODS
from glofas_ewds.rivers import RIVER_RADIUS_KM, nearest_river
from glofas_ewds.store import Place, Run, Store, slug, stamp
from glofas_ewds.thresholds import (
    flood_thresholds,
    threshold_file_name,
    threshold_url,
    threshold_window,
)

#: The environment variable of the data root shared with the sister libraries.
DATA_ROOT: Final = "DATA_ROOT"
#: The name of this library's folder under the data root.
FOLDER: Final = "glofas-ewds"
#: The environment variable that moves this library's folder alone: ``GLOFAS_EWDS_DATA_DIR``.
DATA_DIR: Final = env_name(FOLDER)
#: The first day of Open-Meteo's GloFAS 4 reanalysis (measured on 28 November 2026).
OPEN_METEO_FIRST_DAY: Final = date(1997, 1, 1)
#: Years of history asked from Open-Meteo by default: about 130 of its calls per place.
HISTORY_YEARS: Final = 5

THRESHOLDS_SOURCE: Final = "GloFAS v4 flood thresholds, ECMWF (CEMS auxiliary data)"
OPEN_METEO_HISTORY: Final = (
    "Open-Meteo flood API, seamless_v4 (GloFAS 4: reanalysis, then its forecast archive)"
)
OPEN_METEO_FORECAST: Final = "Open-Meteo flood API, forecast_v4 with its ensemble (GloFAS 4)"
EWDS_HISTORY: Final = "Copernicus EWDS, cems-glofas-historical (GloFAS 4)"
EWDS_FORECAST: Final = "Copernicus EWDS, cems-glofas-forecast (GloFAS 4)"

Fetch = Callable[[str], Any]


def data_folder(folder: Path | str | None = None) -> Path:
    """Where the data of this library are, in this order:

    1. ``folder``;
    2. ``$GLOFAS_EWDS_DATA_DIR``: this library alone somewhere else;
    3. ``$DATA_ROOT/glofas-ewds``: the root shared with Limen and the sister libraries;
    4. ``~/.cache/glofas-ewds``.

    2 and 3 are the rule of every Limen library (:func:`limen_common.data_dir`);
    4 stays this library's own, so a folder filled before keeps being read.
    """
    if folder is not None or os.environ.get(DATA_DIR) or os.environ.get(DATA_ROOT):
        return data_dir(FOLDER, folder).expanduser()
    return Path.home() / ".cache" / FOLDER


def threshold_files(folder: Path, periods: Sequence[int] = RETURN_PERIODS) -> dict[int, Path]:
    """Where the threshold file of each return period is kept under ``folder``."""
    return {years: folder / "thresholds" / threshold_file_name(years) for years in periods}


def download_thresholds(
    folder: Path,
    periods: Sequence[int] = RETURN_PERIODS,
    *,
    opener: Callable[[str], Any] | None = None,
) -> dict[int, Path]:
    """The official threshold files under ``folder``; one already there is not asked again.

    About 173 MB each. ``opener`` opens a URL as a readable stream (default:
    ``httpx``, with the retry policy of :mod:`limen_common.http`: a dropped
    connection, a 429 or a 5xx is asked again); a download that fails leaves
    no file behind.
    """
    files = threshold_files(folder, periods)
    for years, path in files.items():
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(f"{path.name}.part")
        url = threshold_url(years)
        try:
            with (opener or _open)(url) as answer, part.open("wb") as out:
                while block := answer.read(1 << 20):
                    out.write(block)
        except OSError as exc:
            part.unlink(missing_ok=True)
            raise GlofasEwdsError(f"{path.name} was not downloaded: {exc}") from exc
        part.replace(path)
    return files


@contextmanager
def _open(
    url: str,
    *,
    sleep: Callable[[float], None] = time.sleep,
    transport: Any = None,
) -> Iterator[Any]:
    """``url`` as a stream with ``read(n)``, opened with the shared retry policy.

    The retry covers getting the answer; an error while reading the body is
    an ``OSError``, so the caller drops the partial file.
    """
    import httpx
    from limen_common.http import RetryPolicy

    policy = RetryPolicy()
    headers = {"User-Agent": "glofas-ewds"}
    with httpx.Client(
        timeout=600, headers=headers, follow_redirects=True, transport=transport
    ) as client:
        for attempt in range(policy.retries + 1):
            last = attempt == policy.retries
            try:
                with client.stream("GET", url) as answer:
                    if not last and policy.should_retry(answer):
                        pause = policy.wait(attempt, answer)
                    elif answer.status_code >= 400:
                        raise OSError(f"HTTP {answer.status_code}")
                    else:
                        yield _Body(answer.iter_bytes(1 << 20))
                        return
            except httpx.TransportError as exc:
                if last:
                    raise OSError(str(exc)) from exc
                pause = policy.wait(attempt)
            sleep(pause)


class _Body:
    """A body read as ``read(n)``, its ``httpx`` errors as ``OSError``."""

    def __init__(self, chunks: Iterator[bytes]) -> None:
        self._chunks = chunks

    def read(self, _size: int = -1) -> bytes:
        import httpx

        try:
            return next(self._chunks, b"")
        except httpx.HTTPError as exc:
            raise OSError(str(exc)) from exc


def locate(
    name: str,
    longitude: float,
    latitude: float,
    files: Mapping[int, Path],
    *,
    radius_km: float = RIVER_RADIUS_KM,
    place_id: str | None = None,
) -> Place:
    """A place with its river cell and the official thresholds of that cell.

    The river is looked for on the file of the shortest return period (the
    2-year flow). A place with no river within ``radius_km`` is returned
    without one: GloFAS models nothing there.
    """
    shortest = min(files)
    sizes = threshold_window(files[shortest], longitude, latitude, radius_km=radius_km + 5.0)
    river = nearest_river(sizes, longitude, latitude, radius_km=radius_km)
    place = Place(id=place_id or slug(name), name=name, lon=longitude, lat=latitude, river=river)
    node = place.node
    if node is not None:
        place.thresholds = dict(flood_thresholds(files, [node])[node])
        place.thresholds_source = THRESHOLDS_SOURCE
    return place


def _batches(nodes: Sequence[Node]) -> Iterable[list[Node]]:
    for k in range(0, len(nodes), openmeteo.MAX_POINTS):
        yield list(nodes[k : k + openmeteo.MAX_POINTS])


def _with_river(places: Sequence[Place]) -> dict[Node, list[Place]]:
    by_node: dict[Node, list[Place]] = {}
    for place in places:
        node = place.node
        if node is not None:
            by_node.setdefault(node, []).append(place)
    return by_node


def add_history(
    places: Sequence[Place],
    by_node: Mapping[Node, Mapping[date, float]],
    *,
    source: str,
    now: datetime | None = None,
) -> int:
    """Merge daily values into the history of the places that read each node.

    Returns how many places got at least one day.
    """
    fetched = stamp(now or datetime.now(UTC))
    touched = 0
    for node, readers in _with_river(places).items():
        days = by_node.get(node)
        if not days:
            continue
        for place in readers:
            place.history.update(days)
            place.history_source, place.history_fetched = source, fetched
            touched += 1
    return touched


def add_runs(
    places: Sequence[Place],
    by_node: Mapping[Node, tuple[date, Sequence[Sequence[float]]]],
    *,
    source: str,
    now: datetime | None = None,
) -> int:
    """Add a forecast run, ``(run, members)``, to the places that read each node.

    NaN in ``members`` is stored as ``null``. Returns how many places got one.
    """
    fetched = stamp(now or datetime.now(UTC))
    touched = 0
    for node, readers in _with_river(places).items():
        found = by_node.get(node)
        if found is None:
            continue
        run, members = found
        rows = tuple(tuple(None if v != v else float(v) for v in m) for m in members)
        for place in readers:
            place.add_run(Run(run=run, members=rows, source=source, fetched=fetched))
            touched += 1
    return touched


def fill_from_open_meteo(
    places: Sequence[Place],
    *,
    today: date | None = None,
    years: float = HISTORY_YEARS,
    history: bool = True,
    forecast_days: int = FORECAST_DAYS,
    fetch: Fetch = openmeteo.fetch,
    now: datetime | None = None,
) -> dict[str, int]:
    """History and forecast of every place with a river, from Open-Meteo. No key.

    The history goes from ``years`` ago (never before 1 January 1997) to
    yesterday; a place that already has days is asked only for what is after
    its last one. Returns ``{"history": places, "forecast": places}`` filled.
    """
    today = today or datetime.now(UTC).date()
    by_node = _with_river(places)
    filled = {"history": 0, "forecast": 0}
    if history:
        oldest = max(today - timedelta(days=round(365.25 * years)), OPEN_METEO_FIRST_DAY)
        starts: dict[date, list[Node]] = {}
        for node, readers in by_node.items():
            last = min((max(p.history) for p in readers if p.history), default=None)
            start = oldest if last is None else last + timedelta(days=1)
            if start < today:
                starts.setdefault(start, []).append(node)
        for start, nodes in starts.items():
            for batch in _batches(nodes):
                url = openmeteo.flood_url(batch, start=start, end=today - timedelta(days=1))
                days = openmeteo.parse_daily(fetch(url), batch)
                filled["history"] += add_history(places, days, source=OPEN_METEO_HISTORY, now=now)
    for batch in _batches(list(by_node)):
        url = openmeteo.flood_url(
            batch, model=openmeteo.FORECAST, forecast_days=forecast_days, ensemble=True
        )
        runs = openmeteo.parse_members(fetch(url), batch)
        filled["forecast"] += add_runs(places, runs, source=OPEN_METEO_FORECAST, now=now)
    return filled


def fill_from_ewds_files(
    places: Sequence[Place],
    *,
    history: Iterable[Path] = (),
    start: date | None = None,
    end: date | None = None,
    run: date | None = None,
    forecast: Sequence[Path] = (),
    now: datetime | None = None,
) -> dict[str, int]:
    """History and forecast of every place with a river, from EWDS files.

    ``history`` are the files of :func:`~glofas_ewds.download.download_history`
    for ``start`` to ``end``. ``forecast`` are the files of one ``run``: the
    control run first, then (optionally) its ensemble. Needs the ``netcdf`` extra.
    """
    from glofas_ewds.glofas import discharge_by_day, ensemble_members

    nodes = list(_with_river(places))
    filled = {"history": 0, "forecast": 0}
    files = list(history)
    if files and nodes:
        if start is None or end is None:
            raise ValueError("a history needs start and end")
        days = discharge_by_day(files, nodes, start=start, end=end)
        filled["history"] = add_history(places, days, source=EWDS_HISTORY, now=now)
    if forecast and nodes:
        if run is None:
            raise ValueError("a forecast needs its run")
        members: dict[Node, list[list[float]]] = {}
        for path in forecast:
            for node, values in ensemble_members(path, nodes).items():
                members.setdefault(node, []).extend(values.tolist())
        filled["forecast"] = add_runs(
            places, {n: (run, m) for n, m in members.items()}, source=EWDS_FORECAST, now=now
        )
    return filled


def save_all(store: Store, places: Sequence[Place]) -> list[Path]:
    """Write every place to the store."""
    return [store.save(place) for place in places]


__all__ = [
    "DATA_DIR",
    "DATA_ROOT",
    "EWDS_FORECAST",
    "EWDS_HISTORY",
    "FOLDER",
    "HISTORY_YEARS",
    "OPEN_METEO_FIRST_DAY",
    "OPEN_METEO_FORECAST",
    "OPEN_METEO_HISTORY",
    "THRESHOLDS_SOURCE",
    "add_history",
    "add_runs",
    "data_folder",
    "download_thresholds",
    "fill_from_ewds_files",
    "fill_from_open_meteo",
    "locate",
    "save_all",
    "threshold_files",
]
