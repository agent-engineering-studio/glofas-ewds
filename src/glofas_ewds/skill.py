"""How much a forecast is worth, by lead time: the skill of exceedance probabilities.

Pure: nothing here does I/O.

:func:`~glofas_ewds.ensemble.exceedance_by_lead` says, for each day ahead,
which share of the members reaches a threshold. Whether a share of 0.6 three
days ahead is worth acting on is not in one forecast: it is in many past
forecasts set against what happened. GloFAS keeps those past forecasts, the
**reforecasts** (``cems-glofas-reforecast``: the model run again on the
weather forecasts of the time, twice a week, 11 members), and its reanalysis
says what the river did.

:func:`pairs` turns one reforecast of one node into ``(lead, probability,
happened)``; :func:`score` turns many of them into the usual measures:

* **hit rate** (probability of detection): of the days the river reached the
  threshold, the share warned with a probability of at least ``warn_at``;
* **false alarm ratio**: of the days warned, the share it did not;
* **Brier score**: the mean squared error of the probability (0 is perfect),
  and the **Brier skill score** against always forecasting the base rate of
  the same sample (1 perfect, 0 no better, below 0 worse);
* the **reliability diagram**: in each band of probability, how often the
  river did reach the threshold. A reliable 0.3 comes true three times in ten.

"Happened" is the reanalysis reaching the threshold on that day: the model's
own river, not a gauge. A flood the reanalysis misses (a flash flood on a
small basin, :mod:`glofas_ewds.trust`) is not an event here at all, so this
measures how well the forecast foresees the model, the most it can do.

A measure with nothing to measure is ``None``: no event, no hit rate; no
warning, no false alarm ratio. Never 0, never a neutral 0.5.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Any, Final

import numpy.typing as npt

from glofas_ewds.ensemble import exceedance_by_lead

#: The probability from which a forecast counts as a warning.
WARN_AT: Final = 0.5
#: Bands of the reliability diagram.
BINS: Final = 10


@dataclass(frozen=True, slots=True)
class Band:
    """One band of the reliability diagram: forecasts in ``[low, high)``."""

    low: float
    high: float
    #: How many forecasts fell in the band.
    forecasts: int
    #: Their mean probability, and how often the threshold was reached.
    #: ``None`` for an empty band.
    mean_probability: float | None
    observed_frequency: float | None


@dataclass(frozen=True, slots=True)
class Skill:
    """The skill of a set of probability forecasts against what happened."""

    #: Forecasts scored, and the days among them the threshold was reached.
    forecasts: int
    events: int
    #: The warnings (probability >= ``warn_at``) against the events.
    hits: int
    misses: int
    false_alarms: int
    correct_negatives: int
    warn_at: float
    #: ``hits / events``; ``None`` with no event.
    hit_rate: float | None
    #: ``false_alarms / (hits + false_alarms)``; ``None`` with no warning.
    false_alarm_ratio: float | None
    #: Mean squared error of the probability; ``None`` with no forecast.
    brier: float | None
    #: ``1 - brier / brier of the base rate``; ``None`` when the base rate is
    #: 0 or 1 (nothing to beat).
    brier_skill: float | None
    reliability: tuple[Band, ...]

    @property
    def base_rate(self) -> float | None:
        """The share of forecasts on days the threshold was reached."""
        return self.events / self.forecasts if self.forecasts else None

    def as_dict(self, digits: int = 3) -> dict[str, Any]:
        """For JSON, with the measures rounded to ``digits``."""
        out = asdict(self)
        for key, value in out.items():
            if isinstance(value, float):
                out[key] = round(value, digits)
        out["reliability"] = [
            {k: round(v, digits) if isinstance(v, float) else v for k, v in band.items()}
            for band in out["reliability"]
        ]
        base = self.base_rate
        out["base_rate"] = None if base is None else round(base, digits)
        return out


def pairs(
    members: npt.ArrayLike,
    run: date,
    history: Mapping[date, float],
    threshold: float | None,
) -> list[tuple[int, float, bool]]:
    """``(lead in days, probability, happened)`` for one forecast of one node.

    ``members`` is (member, lead time) as
    :func:`~glofas_ewds.glofas.reforecast_members` gives it; the lead time
    ``k`` days (``leadtime_hour`` 24·k) is the mean of the day ``run + k - 1``,
    which is the day ``history`` keys it by (as
    :func:`~glofas_ewds.glofas.discharge_by_day` does). A lead with no member
    or no value in ``history`` is left out: not known is not "no flood".
    Nothing at all without a threshold.
    """
    shares = exceedance_by_lead(members, threshold)
    if shares is None or threshold is None:
        return []
    out: list[tuple[int, float, bool]] = []
    for k, share in enumerate(shares):
        seen = history.get(run + timedelta(days=k))
        if seen is None or not math.isfinite(share) or not math.isfinite(seen):
            continue
        out.append((k + 1, share, seen >= threshold))
    return out


def _band(low: float, high: float, inside: list[tuple[float, bool]]) -> Band:
    if not inside:
        return Band(low, high, 0, None, None)
    return Band(
        low,
        high,
        len(inside),
        sum(p for p, _ in inside) / len(inside),
        sum(o for _, o in inside) / len(inside),
    )


def score(
    forecasts: Iterable[tuple[float, bool]], *, warn_at: float = WARN_AT, bins: int = BINS
) -> Skill:
    """The skill of ``(probability, happened)`` pairs (see the module)."""
    if not 0.0 < warn_at <= 1.0:
        raise ValueError(f"warn_at is in (0, 1], got {warn_at}")
    if bins < 1:
        raise ValueError(f"at least one band, got {bins}")
    data = [(float(p), bool(o)) for p, o in forecasts]
    for p, _ in data:
        if not 0.0 <= p <= 1.0:
            raise ValueError(f"a probability is between 0 and 1, got {p}")
    n = len(data)
    events = sum(o for _, o in data)
    hits = sum(1 for p, o in data if o and p >= warn_at)
    false_alarms = sum(1 for p, o in data if not o and p >= warn_at)
    misses = events - hits
    brier = sum((p - o) ** 2 for p, o in data) / n if n else None
    base = events / n if n else None
    reference = None if base is None else base * (1 - base)
    brier_skill = (
        None if brier is None or not reference else 1.0 - brier / reference
    )  # reference == 0: base rate 0 or 1, nothing to beat
    edges = [k / bins for k in range(bins + 1)]
    bands = tuple(
        _band(
            edges[k],
            edges[k + 1],
            [(p, o) for p, o in data if edges[k] <= p < edges[k + 1] or (k == bins - 1 and p == 1)],
        )
        for k in range(bins)
    )
    return Skill(
        forecasts=n,
        events=events,
        hits=hits,
        misses=misses,
        false_alarms=false_alarms,
        correct_negatives=n - events - false_alarms,
        warn_at=warn_at,
        hit_rate=hits / events if events else None,
        false_alarm_ratio=false_alarms / (hits + false_alarms) if hits + false_alarms else None,
        brier=brier,
        brier_skill=brier_skill,
        reliability=bands,
    )


def by_lead(
    scored: Iterable[tuple[int, float, bool]], *, warn_at: float = WARN_AT, bins: int = BINS
) -> dict[int, Skill]:
    """:func:`score` for each lead time of :func:`pairs`' output, by lead in days."""
    leads: dict[int, list[tuple[float, bool]]] = {}
    for lead, p, o in scored:
        leads.setdefault(lead, []).append((p, o))
    return {k: score(v, warn_at=warn_at, bins=bins) for k, v in sorted(leads.items())}


__all__ = ["BINS", "WARN_AT", "Band", "Skill", "by_lead", "pairs", "score"]
