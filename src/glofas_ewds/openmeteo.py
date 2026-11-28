"""The same GloFAS 4 numbers from Open-Meteo, for whoever has no EWDS account.

The EWDS needs an account, a licence accepted per dataset and a queue of
minutes. The `Open-Meteo flood API <https://open-meteo.com/en/docs/flood-api>`_
serves the same GloFAS 4 discharge with no key, point by point: the cell
:func:`~glofas_ewds.cells.open_meteo_cell` names is the one whose values it
returns (28 nodes out of 28 on 11 October 2026, and again every week in
``live.yml``). This module asks it with the standard library alone.

It is the small door, not the main one: a few nodes, a few years. The public
API counts a call for every two weeks of every point (a node's two years are
about 52 calls) and caps a day at 10,000; for Italy in bulk, use the EWDS.
After 2024 its history is its forecast archive, not the reanalysis.

The builders and the parsers are pure; :func:`fetch` is the only I/O.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from collections.abc import Sequence
from datetime import date
from typing import Any, Final

from glofas_ewds.cells import Node
from glofas_ewds.errors import GlofasEwdsError

FLOOD_API: Final = "https://flood-api.open-meteo.com/v1/flood"
#: GloFAS 4 reanalysis (from 1984), then its forecast archive, then the forecast.
SEAMLESS: Final = "seamless_v4"
#: The reanalysis alone.
CONSOLIDATED: Final = "consolidated_v4"
#: The daily forecast alone: the control run, and with ``ensemble`` its 50 members.
FORECAST: Final = "forecast_v4"
#: Points per request: more and the URL gets too long.
MAX_POINTS: Final = 50

_VARIABLE = "river_discharge"


def flood_url(
    nodes: Sequence[Node],
    *,
    model: str = SEAMLESS,
    start: date | None = None,
    end: date | None = None,
    forecast_days: int | None = None,
    ensemble: bool = False,
) -> str:
    """The URL of the daily discharge of ``nodes``.

    With ``start`` and ``end``: the history between them. With
    ``forecast_days``: the forecast from today; ``ensemble`` adds the members.
    """
    if not nodes:
        raise ValueError("no nodes to ask for")
    if len(nodes) > MAX_POINTS:
        raise ValueError(f"at most {MAX_POINTS} nodes per request, got {len(nodes)}")
    if (start is None) != (end is None):
        raise ValueError("a history needs both start and end")
    if start is None and forecast_days is None:
        raise ValueError("ask for a history (start, end) or a forecast (forecast_days)")
    params: dict[str, str] = {
        "longitude": ",".join(f"{lon:.3f}" for lon, _ in nodes),
        "latitude": ",".join(f"{lat:.3f}" for _, lat in nodes),
        "daily": _VARIABLE,
        "models": model,
    }
    if start is not None and end is not None:
        params |= {"start_date": start.isoformat(), "end_date": end.isoformat()}
    if forecast_days is not None:
        params["forecast_days"] = str(forecast_days)
    if ensemble:
        params["ensemble"] = "true"
    return f"{FLOOD_API}?{urllib.parse.urlencode(params, safe=',')}"


def _points(payload: Any, count: int) -> list[dict[str, Any]]:
    points = payload if isinstance(payload, list) else [payload]
    if len(points) != count or not all(isinstance(p, dict) and "daily" in p for p in points):
        reason = payload.get("reason") if isinstance(payload, dict) else None
        raise GlofasEwdsError(
            f"Open-Meteo did not answer for {count} nodes: {reason or 'no daily'}"
        )
    return points


def parse_daily(payload: Any, nodes: Sequence[Node]) -> dict[Node, dict[date, float]]:
    """``{node: {day: m³/s}}`` from an answer; a day without a value is left out."""
    out: dict[Node, dict[date, float]] = {}
    for node, point in zip(nodes, _points(payload, len(nodes)), strict=True):
        daily = point["daily"]
        out[node] = {
            date.fromisoformat(day): float(value)
            for day, value in zip(daily["time"], daily.get(_VARIABLE) or [], strict=False)
            if value is not None
        }
    return out


def parse_members(
    payload: Any, nodes: Sequence[Node]
) -> dict[Node, tuple[date, list[list[float]]]]:
    """``{node: (first day, members)}`` from an ensemble answer.

    ``members`` is (member, lead time) with NaN where there is no value, the
    control run first: what :func:`~glofas_ewds.ensemble.exceedance_probability`
    and :func:`~glofas_ewds.ensemble.peak_day` take. A node without a single
    value is left out.
    """
    out: dict[Node, tuple[date, list[list[float]]]] = {}
    for node, point in zip(nodes, _points(payload, len(nodes)), strict=True):
        daily = point["daily"]
        names = [_VARIABLE, *sorted(k for k in daily if k.startswith(f"{_VARIABLE}_member"))]
        rows = [
            [float("nan") if v is None else float(v) for v in daily.get(name) or []]
            for name in names
        ]
        rows = [r for r in rows if any(v == v for v in r)]
        if rows and daily["time"]:
            out[node] = (date.fromisoformat(daily["time"][0]), rows)
    return out


def fetch(url: str, *, timeout: float = 60.0, retries: int = 2, pause: float = 3.0) -> Any:
    """The JSON at ``url``; :class:`~glofas_ewds.errors.GlofasEwdsError` if it does not come.

    A request that fails (a timeout, a dropped connection) is sent again up to
    ``retries`` times, ``pause`` seconds apart.
    """
    if not url.startswith(FLOOD_API):
        raise ValueError(f"not an Open-Meteo flood URL: {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "glofas-ewds"})
    last: Exception | None = None
    for attempt in range(retries + 1):
        if attempt:
            time.sleep(pause)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as answer:
                return json.loads(answer.read())
        except (OSError, ValueError) as exc:
            last = exc
    raise GlofasEwdsError(f"Open-Meteo did not answer: {last}") from last


__all__ = [
    "CONSOLIDATED",
    "FLOOD_API",
    "FORECAST",
    "MAX_POINTS",
    "SEAMLESS",
    "fetch",
    "flood_url",
    "parse_daily",
    "parse_members",
]
