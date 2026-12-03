"""Download EWDS files to a folder, one month (or one run) per file.

Synchronous, like ``cdsapi``: from async code call these in a thread, or use
:class:`~glofas_ewds.client.EwdsClient`. They work with any object that has
``retrieve(dataset, request, target)``, so you can pass a ``cdsapi.Client``,
your own wrapper (a budget, a queue timeout) or a fake in tests.

Every function can be run again: a file already there is not requested.
Each download goes to ``<name>.part`` and is renamed when complete, so a
request you stopped waiting for never leaves half a file that passes for a
whole one.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any, Protocol

from glofas_ewds.fwi import FIRE_DATASET, FIRE_VERSION, fire_request
from glofas_ewds.request import (
    CONTROL,
    ENSEMBLE,
    FORECAST_DATASET,
    GLOFAS_VERSION,
    HISTORICAL_DATASET,
    ITALY,
    REFORECAST_CONTROL,
    REFORECAST_DATASET,
    REFORECAST_ENSEMBLE,
    Area,
    forecast_request,
    historical_request,
    months,
    reforecast_request,
)


class Retriever(Protocol):
    """What ``cdsapi.Client`` offers and these functions use."""

    def retrieve(self, name: str, request: dict[str, Any], target: str) -> Any: ...


def _no_combination(exc: Exception) -> bool:
    # What the EWDS answers when a month has no consolidated data yet.
    return "valid combination" in str(exc)


def _area_tag(area: Area) -> str:
    return "" if area == ITALY else "_" + "_".join(f"{v:g}" for v in area)


def _fetch(client: Retriever, dataset: str, request: dict[str, Any], target: Path) -> None:
    part = target.with_suffix(".part")
    client.retrieve(dataset, request, str(part))
    part.rename(target)


def _monthly(
    folder: Path,
    start: date,
    end: date,
    *,
    client: Retriever,
    dataset: str,
    prefix: str,
    build: Callable[..., dict[str, Any]],
    fallback: str,
    area: Area,
) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    files: list[Path] = []
    for year, month, days in months(start, end):
        # The days are in the name: the month at the edge of the window grows
        # every day, and yesterday's partial month must not pass for today's.
        target = folder / f"{prefix}_{year}{month:02d}_{days[0]}-{days[-1]}{_area_tag(area)}.nc"
        if not target.exists():
            try:
                _fetch(client, dataset, build(year, month, days, area=area), target)
            except Exception as exc:
                if not _no_combination(exc):
                    raise
                _fetch(
                    client, dataset, build(year, month, days, product=fallback, area=area), target
                )
        files.append(target)
    return files


def download_history(
    folder: Path, start: date, end: date, *, client: Retriever, area: Area = ITALY
) -> list[Path]:
    """GloFAS 4 daily discharge, one NetCDF per month; intermediate where the
    consolidated history does not reach yet."""
    return _monthly(
        folder,
        start,
        end,
        client=client,
        dataset=HISTORICAL_DATASET,
        prefix=f"glofas_{GLOFAS_VERSION}",
        build=historical_request,
        fallback="intermediate",
        area=area,
    )


def _run(folder: Path, run: date, *, client: Retriever, area: Area, product: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    kind = "forecast" if product == CONTROL else "ensemble"
    target = folder / f"glofas_{kind}_{run.isoformat()}{_area_tag(area)}.nc"
    if not target.exists():
        _fetch(client, FORECAST_DATASET, forecast_request(run, area=area, product=product), target)
    return target


def download_forecast(folder: Path, run: date, *, client: Retriever, area: Area = ITALY) -> Path:
    """The control forecast of ``run``, one NetCDF."""
    return _run(folder, run, client=client, area=area, product=CONTROL)


def download_ensemble(folder: Path, run: date, *, client: Retriever, area: Area = ITALY) -> Path:
    """The 50 perturbed members of ``run``, one NetCDF (about 90 MB for Italy)."""
    return _run(folder, run, client=client, area=area, product=ENSEMBLE)


def download_reforecast(
    folder: Path,
    year: int,
    month: int,
    days: list[str],
    *,
    client: Retriever,
    area: Area = ITALY,
    ensemble: bool = True,
) -> Path:
    """The reforecasts of ``days`` of one month of ``year``, one NetCDF.

    ``ensemble`` False: the control run alone; True: the 10 perturbed members
    (read both for the 11). Read it with
    :func:`~glofas_ewds.glofas.reforecast_members`.
    """
    folder.mkdir(parents=True, exist_ok=True)
    product = REFORECAST_ENSEMBLE if ensemble else REFORECAST_CONTROL
    kind = "ensemble" if ensemble else "control"
    target = (
        folder / f"glofas_reforecast_{kind}_{year}{month:02d}_"
        f"{days[0]}-{days[-1]}{_area_tag(area)}.nc"
    )
    if not target.exists():
        request = reforecast_request(year, month, days, area=area, product=product)
        _fetch(client, REFORECAST_DATASET, request, target)
    return target


def download_fire(
    folder: Path, start: date, end: date, *, client: Retriever, area: Area = ITALY
) -> list[Path]:
    """The Copernicus FWI components, one NetCDF per month."""
    return _monthly(
        folder,
        start,
        end,
        client=client,
        dataset=FIRE_DATASET,
        prefix=f"cems_fire_{FIRE_VERSION}",
        build=fire_request,
        fallback="intermediate_dataset",
        area=area,
    )


__all__ = [
    "Retriever",
    "download_ensemble",
    "download_fire",
    "download_forecast",
    "download_history",
    "download_reforecast",
]
