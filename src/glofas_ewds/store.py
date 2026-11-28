"""Places and their rivers, kept on disk: what the facts, the MCP server and the UI read.

Pure Python and JSON: no network, no NetCDF.

The EWDS needs an account and a queue of minutes, and a public page cannot
wait minutes. So everything that answers a question reads a **store**: a
folder with one JSON file per place, filled beforehand (``glofas-ewds init``,
``glofas-ewds update``) and read as it is. Every piece of data in it carries
where it came from and when it was fetched, so an answer can say how old it is.

A :class:`Place` holds a town, the river cell found for it
(:func:`~glofas_ewds.rivers.nearest_river`), the official thresholds of that
cell, the daily history and the last forecast runs, newest last.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Final

from glofas_ewds.cells import Node, distance_km, point_for_cell
from glofas_ewds.errors import GlofasEwdsError
from glofas_ewds.rivers import River

#: Forecast runs kept per place; older ones are dropped.
MAX_RUNS: Final = 10
#: The folder of the places inside a data folder.
PLACES: Final = "places"


def stamp(time: datetime) -> str:
    """A time as the store writes it: ``2026-11-28T15:04Z``, always UTC."""
    return f"{time.astimezone(UTC):%Y-%m-%dT%H:%MZ}"


def slug(name: str) -> str:
    """A file-safe id from a name: ``Campi Bisenzio`` gives ``campi-bisenzio``."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    found = re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")
    if not found:
        raise GlofasEwdsError(f"no id can be made from the name {name!r}")
    return found


@dataclass(frozen=True, slots=True)
class Run:
    """One forecast run of a node: (member, lead time), the control run first."""

    run: date
    members: tuple[tuple[float | None, ...], ...]
    source: str
    fetched: str


@dataclass(slots=True)
class Place:
    """A place, its river and what was downloaded for it."""

    id: str
    name: str
    lon: float
    lat: float
    #: The river cell; ``None`` when GloFAS models no river within reach.
    river: River | None = None
    #: The official thresholds of the river cell, ``{years: m³/s}``.
    thresholds: dict[int, float | None] = field(default_factory=dict)
    thresholds_source: str | None = None
    #: Daily discharge of the river cell, m³/s.
    history: dict[date, float] = field(default_factory=dict)
    history_source: str | None = None
    history_fetched: str | None = None
    #: Forecast runs, oldest first.
    runs: list[Run] = field(default_factory=list)

    @property
    def node(self) -> Node | None:
        """The point to give every reader for this river; ``None`` without a river."""
        return None if self.river is None else point_for_cell(self.river.cell)

    def add_run(self, run: Run) -> None:
        """Keep ``run``, replacing one of the same day; drop the oldest past :data:`MAX_RUNS`."""
        kept = [r for r in self.runs if r.run != run.run]
        self.runs = sorted([*kept, run], key=lambda r: r.run)[-MAX_RUNS:]


def _river_to(river: River | None) -> dict[str, Any] | None:
    if river is None:
        return None
    return {
        "cell": list(river.cell),
        "size": river.size,
        "distance_km": river.distance_km,
        "own_cell": list(river.own_cell),
        "own_size": river.own_size,
    }


def _river_from(data: dict[str, Any] | None) -> River | None:
    if data is None:
        return None
    return River(
        cell=(float(data["cell"][0]), float(data["cell"][1])),
        size=float(data["size"]),
        distance_km=float(data["distance_km"]),
        own_cell=(float(data["own_cell"][0]), float(data["own_cell"][1])),
        own_size=None if data.get("own_size") is None else float(data["own_size"]),
    )


def to_json(place: Place) -> dict[str, Any]:
    """A place as plain JSON types."""
    return {
        "id": place.id,
        "name": place.name,
        "lon": place.lon,
        "lat": place.lat,
        "river": _river_to(place.river),
        "thresholds": {str(y): t for y, t in sorted(place.thresholds.items())},
        "thresholds_source": place.thresholds_source,
        "history": {
            "source": place.history_source,
            "fetched": place.history_fetched,
            "days": {d.isoformat(): v for d, v in sorted(place.history.items())},
        },
        "runs": [
            {
                "run": r.run.isoformat(),
                "source": r.source,
                "fetched": r.fetched,
                "members": [list(m) for m in r.members],
            }
            for r in place.runs
        ],
    }


def from_json(data: dict[str, Any]) -> Place:
    """A place from what :func:`to_json` wrote."""
    history = data.get("history") or {}
    return Place(
        id=str(data["id"]),
        name=str(data["name"]),
        lon=float(data["lon"]),
        lat=float(data["lat"]),
        river=_river_from(data.get("river")),
        thresholds={
            int(y): None if t is None else float(t)
            for y, t in (data.get("thresholds") or {}).items()
        },
        thresholds_source=data.get("thresholds_source"),
        history={date.fromisoformat(d): float(v) for d, v in (history.get("days") or {}).items()},
        history_source=history.get("source"),
        history_fetched=history.get("fetched"),
        runs=[
            Run(
                run=date.fromisoformat(r["run"]),
                members=tuple(
                    tuple(None if v is None else float(v) for v in m) for m in r["members"]
                ),
                source=str(r["source"]),
                fetched=str(r["fetched"]),
            )
            for r in data.get("runs") or []
        ],
    )


class Store:
    """The places of a data folder, one JSON file each under ``places/``."""

    def __init__(self, folder: Path | str) -> None:
        self.folder = Path(folder)

    @property
    def _places(self) -> Path:
        return self.folder / PLACES

    def ids(self) -> list[str]:
        """The ids of the places in the store, sorted."""
        return sorted(p.stem for p in self._places.glob("*.json")) if self._places.is_dir() else []

    def load(self, place_id: str) -> Place:
        """The place ``place_id``; :class:`~glofas_ewds.errors.GlofasEwdsError` if unknown."""
        path = self._places / f"{slug(place_id)}.json"
        if not path.is_file():
            known = ", ".join(self.ids()) or "none: run `glofas-ewds init` first"
            raise GlofasEwdsError(f"no place {place_id!r} in {self.folder} (places: {known})")
        return from_json(json.loads(path.read_text()))

    def places(self) -> list[Place]:
        """Every place of the store."""
        return [self.load(i) for i in self.ids()]

    def save(self, place: Place) -> Path:
        """Write ``place``; never half a file (``.part``, then rename)."""
        self._places.mkdir(parents=True, exist_ok=True)
        path = self._places / f"{place.id}.json"
        part = path.with_name(f"{path.name}.part")
        part.write_text(json.dumps(to_json(place), ensure_ascii=False) + "\n")
        part.replace(path)
        return path

    def nearest(self, longitude: float, latitude: float) -> tuple[Place, float] | None:
        """The stored place nearest a point, and its distance in km; ``None`` if empty."""
        found = [(p, distance_km((longitude, latitude), (p.lon, p.lat))) for p in self.places()]
        return min(found, key=lambda pk: pk[1]) if found else None


__all__ = ["MAX_RUNS", "PLACES", "Place", "Run", "Store", "from_json", "slug", "stamp", "to_json"]
