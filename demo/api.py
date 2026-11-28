"""The API behind the demo page: the river of a place, as JSON, from the store.

    uvicorn --app-dir demo api:app --port 8008

Every answer is made with the public functions of glofas-ewds and read from
the store on disk (``glofas-ewds init``, ``glofas-ewds update``): nothing here
asks the network, so the page answers at once and says how old its data are.
The page in ``web/`` is the only client; nothing here is an alert service.

    /api/health         is it up, and how many places are stored
    /api/places         the places of the store, how old their data are, and the one to open
    /api/place/{id}     everything about one place: river, trust, discharge, forecast,
                        and the last year of daily discharge for the chart

    GLOFAS_EWDS_DATA    the data folder (default: $DATA_ROOT/glofas-ewds, else ~/.cache)
    GLOFAS_EWDS_PLACE   the id of the place the page opens on (default: the first)
"""

from __future__ import annotations

import os
from datetime import timedelta
from typing import Any

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from glofas_ewds import Facts, GlofasEwdsError, Store, __version__
from glofas_ewds.local import data_folder

#: Days of daily discharge sent for the chart of a place.
CHART_DAYS = 365

CREDITS = [
    {
        "what": "River discharge",
        "who": "GloFAS, Copernicus Emergency Management Service (CEMS)",
        "url": "https://global-flood.emergency.copernicus.eu/",
    },
    {
        "what": "Flood thresholds",
        "who": "GloFAS v4 flood thresholds, ECMWF (CEMS auxiliary data)",
        "url": "https://confluence.ecmwf.int/display/CEMS/Auxiliary+Data",
    },
]


def facts() -> Facts:
    return Facts(Store(data_folder(os.environ.get("GLOFAS_EWDS_DATA") or None)))


def health(_: Request) -> JSONResponse:
    return JSONResponse({"ok": True, "version": __version__, "places": len(facts().store.ids())})


def places(_: Request) -> JSONResponse:
    found = facts().places()
    ids = [p["id"] for p in found["places"]]
    wanted = os.environ.get("GLOFAS_EWDS_PLACE") or ""
    found["default"] = wanted if wanted in ids else (ids[0] if ids else None)
    return JSONResponse(found)


def place(request: Request) -> JSONResponse:
    answers = facts()
    try:
        stored = answers.store.load(request.path_params["id"])
    except GlofasEwdsError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    summary: dict[str, Any] = answers.summary(stored.id)
    chart: list[dict[str, Any]] = []
    if stored.history:
        first = max(stored.history) - timedelta(days=CHART_DAYS - 1)
        chart = [
            {"day": day.isoformat(), "m3s": round(value, 1)}
            for day, value in sorted(stored.history.items())
            if day >= first
        ]
    return JSONResponse({**summary, "history_days": chart, "credits": CREDITS})


app = Starlette(
    routes=[
        Route("/api/health", health),
        Route("/api/places", places),
        Route("/api/place/{id}", place),
    ],
    middleware=[Middleware(GZipMiddleware, minimum_size=1024)],
)
