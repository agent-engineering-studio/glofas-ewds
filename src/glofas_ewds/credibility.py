"""What stands behind a forecast peak: members and runs, as facts.

Pure: nothing here does I/O.

One control run over a threshold is the weakest alarm there is, and it is
what a discharge ratio alone fires on. Two more things are already in the
data and cost nothing:

* **the ensemble**: 51 forecasts of the same run. Three of them over the
  2-year flood and forty of them over it are the same control run and very
  different news;
* **the runs before**: a peak that yesterday's and the day before's runs
  already forecast for the same days is not a peak that appeared this morning.

:func:`credibility` puts them in one record. It holds **facts, not a
verdict**: no score, no level of alert. Whether three members out of 51 are
enough to hold an alarm back is the decision of whoever raises the alarm, and
how often a peak with a given share is followed by a flood is measured on
years of archived forecasts (``cems-glofas-reforecast``) by
:mod:`glofas_ewds.skill`, not here.
Read it next to :func:`~glofas_ewds.trust.trust`, which says what GloFAS saw
of the known floods on rivers of that size.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np
import numpy.typing as npt

from glofas_ewds.ensemble import exceedance_probability, peak_day
from glofas_ewds.return_period import RETURN_PERIODS


@dataclass(frozen=True, slots=True)
class Credibility:
    """A forecast peak, and how many forecasts stand behind it."""

    #: The peak of the control run (m³/s) and its day.
    peak: float
    peak_day: date
    #: The longest return period the control peak reaches; ``None`` below 2 years.
    years: int | None
    #: The 2-year level the members and the runs are counted against (m³/s).
    level: float
    #: Members that vote, and how many of them reach the 2-year level.
    members: int
    members_over: int
    #: ``members_over / members``.
    share: float
    #: Earlier runs of this node that were given.
    earlier_runs: int
    #: How many runs in a row, ending with this one, reach the 2-year level on
    #: the days this run covers: 0 when this run does not. ``None`` with no
    #: earlier run: not known, which is not "the first time".
    runs_in_a_row: int | None


def _control(members: npt.ArrayLike) -> npt.NDArray[np.float64]:
    first: npt.NDArray[np.float64] = np.atleast_2d(np.asarray(members, dtype=float))[0]
    return first


def _reaches(members: npt.ArrayLike, run: date, level: float, since: date) -> bool:
    """Does the control run of ``run`` reach ``level`` on a day from ``since`` on?"""
    tail = _control(members)[max((since - run).days, 0) :]
    return bool(tail.size and np.isfinite(tail).any() and np.nanmax(tail) >= level)


def credibility(
    members: npt.ArrayLike,
    run: date,
    thresholds: Mapping[int, float | None],
    *,
    previous: Sequence[tuple[date, npt.ArrayLike]] = (),
) -> Credibility | None:
    """What stands behind the forecast of ``run``.

    ``members`` is (member, lead time) with the control run first, as
    :func:`~glofas_ewds.glofas.ensemble_members` and
    :func:`~glofas_ewds.openmeteo.parse_members` give it. ``thresholds`` is
    ``{years: m³/s}`` for the same cell. ``previous`` is earlier runs of the
    same node, ``(run, members)``, in any order; runs that are not earlier
    are ignored.

    ``None`` when there is nothing to count against: no 2-year threshold, or
    a control run that is all masked. "I don't know" is not "no alarm".
    """
    level = thresholds.get(RETURN_PERIODS[0])
    control = _control(members)
    if level is None or level <= 0 or not np.isfinite(control).any():
        return None
    share = exceedance_probability(members, level)
    day = peak_day(control, run)
    if share is None or day is None:  # pragma: no cover - excluded by the checks above
        return None
    peak = float(np.nanmax(control))
    reached = [y for y, t in thresholds.items() if t is not None and t > 0 and peak >= t]
    voters = int(np.isfinite(np.atleast_2d(np.asarray(members, dtype=float))).any(axis=1).sum())
    earlier = sorted(((r, m) for r, m in previous if r < run), key=lambda rm: rm[0], reverse=True)
    in_a_row: int | None = None
    if earlier:
        in_a_row = 0
        if reached:
            in_a_row = 1
            for before, values in earlier:
                if not _reaches(values, before, level, run):
                    break
                in_a_row += 1
    return Credibility(
        peak=peak,
        peak_day=day,
        years=max(reached) if reached else None,
        level=float(level),
        members=voters,
        members_over=round(share * voters),
        share=share,
        earlier_runs=len(earlier),
        runs_in_a_row=in_a_row,
    )


__all__ = ["Credibility", "credibility"]
