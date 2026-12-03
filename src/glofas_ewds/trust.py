"""How far the discharge of a node can be trusted, before you look at it.

Pure: nothing here does I/O.

GloFAS is a model of the rivers of the world on 0.05° cells (about 5 km), fed
with rain on a much coarser grid, and what it gives is the mean of a day. Two
things follow, and neither raises an error:

* **A cell is not a river.** The river of a place is in one of the cells
  around it, and a small stream is in none: the model has no channel there.
* **A day is not a flood.** A flood that rises and falls in six hours on a
  basin of a few hundred km² is a small bump in a daily mean, when the rain
  that caused it is in the model at all.

:func:`trust` turns what is known about a node (its river cell, from
:func:`~glofas_ewds.rivers.nearest_river`) into a level and its reasons. The
levels are by the **size of the river**: the official 2-year flow of its cell.
:data:`KNOWN_FLOODS` is the record behind them: 41 Italian floods since 1997,
and whether GloFAS reached its own 2-year level on the days of the flood
(``benchmarks/floods.py``, checked in CI; the benchmark fails if these numbers
and its results differ). It is a record of the **reanalysis**: what the model
holds of each flood once the weather is known, not what was forecast before.

What this cannot see: dams and diversions (the Tiber and the Adige are held
back upstream, and the model's thresholds are not), and a levee that breaks.
A level is about the model, not about the danger.

The words are :class:`limen_common.Level`, the scale every Limen library
shares; :meth:`Trust.common` gives the same answer as a
:class:`limen_common.Reliability`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from limen_common import Level, Reliability
from limen_common.reliability import LEVEL_CUTOFFS

from glofas_ewds.rivers import River

#: The 2-year flow (m³/s) from which a river is "large", and "medium".
LARGE_M3S: Final = 300.0
MEDIUM_M3S: Final = 100.0
#: A river cell further than this from the place may be another river.
FAR_KM: Final = 5.0

#: ``{size: {kind: (floods GloFAS saw, known floods)}}``. Seen: the reanalysis
#: reached the official 2-year level of the cell inside the days of the flood.
#: ``long`` is days of wide rain, ``flash`` a few hours of storm.
KNOWN_FLOODS: Final[dict[str, dict[str, tuple[int, int]]]] = {
    "large": {"long": (16, 18), "flash": (0, 1)},
    "medium": {"long": (4, 5), "flash": (0, 1)},
    "small": {"long": (5, 5), "flash": (4, 11)},
}
#: What :data:`KNOWN_FLOODS` was measured on, for whoever quotes it.
MEASURED_ON: Final = (
    "Italian floods from 1997 to 2024, GloFAS 4 reanalysis against the official "
    "2-year level of the river cell: what the model holds of each flood, not the "
    "forecasts issued at the time"
)

#: What each reason means, for whoever shows it.
REASONS: Final[dict[str, str]] = {
    "no_river": "GloFAS models no river within reach of this place",
    "small_river": "a small river: a flash flood is shorter than the day GloFAS averages",
    "medium_river": "a medium river: long rain is seen, a short storm may not be",
    "river_far": "the river cell is far from the place: it may be another river",
    "other_cell": "the river is in another cell than the one under the place",
}

_LEVELS: Final = {
    "large": Level.GOOD,
    "medium": Level.FAIR,
    "small": Level.POOR,
    "none": Level.NONE,
}
#: The score each level starts at, on the shared scale.
_FLOOR: Final = {level: start for start, level in LEVEL_CUTOFFS}


@dataclass(frozen=True, slots=True)
class Trust:
    """How far to trust the discharge of a node."""

    #: ``good``, ``fair``, ``poor`` or ``none``: a :class:`limen_common.Level`,
    #: which is a ``str`` and compares equal to the word.
    level: Level
    #: ``large``, ``medium``, ``small`` or ``none``: the size of the river.
    size: str
    #: Keys of :data:`REASONS`.
    reasons: tuple[str, ...]
    #: Known floods on rivers of this size that GloFAS saw, and how many are
    #: known: a reanalysis, not the forecasts of the time (:data:`MEASURED_ON`).
    seen: int
    known: int

    def common(self) -> Reliability:
        """This trust on the scale every Limen library shares (:class:`limen_common.Reliability`).

        Not measured where GloFAS models no river. Otherwise the score is the
        one where the shared scale starts the same word (good 0.7, fair 0.4,
        poor 0.0), so :attr:`Reliability.level` is :attr:`level`: the levels
        here are classes of river size, not a measured probability, and no
        finer number is claimed. The reasons are the sentences of
        :data:`REASONS` and the record of known floods behind the level.
        """
        words = tuple(REASONS[r] for r in self.reasons)
        if self.level == Level.NONE:
            return Reliability.not_measured(*words)
        record = (
            f"GloFAS reached the 2-year flow in {self.seen} of {self.known} known floods "
            f"on {self.size} rivers ({MEASURED_ON})"
        )
        return Reliability.of(_FLOOR[self.level], *words, record)


def size_class(size: float | None) -> str:
    """``large``, ``medium``, ``small`` or ``none`` for a 2-year flow in m³/s."""
    if size is None or size <= 0:
        return "none"
    if size >= LARGE_M3S:
        return "large"
    return "medium" if size >= MEDIUM_M3S else "small"


def trust(river: River | None) -> Trust:
    """The trust of a node whose river is ``river`` (``None``: no river found).

    The level is the size of the river; a river cell more than
    :data:`FAR_KM` from the place is never better than ``fair``.
    """
    if river is None:
        return Trust(level=Level.NONE, size="none", reasons=("no_river",), seen=0, known=0)
    size = size_class(river.size)
    reasons: list[str] = []
    if size != "large":
        reasons.append(f"{size}_river")
    level = _LEVELS[size]
    if river.distance_km > FAR_KM:
        reasons.append("river_far")
        if level == Level.GOOD:
            level = Level.FAIR
    if river.moved:
        reasons.append("other_cell")
    seen = sum(s for s, _ in KNOWN_FLOODS[size].values())
    known = sum(k for _, k in KNOWN_FLOODS[size].values())
    return Trust(level=level, size=size, reasons=tuple(reasons), seen=seen, known=known)


__all__ = [
    "FAR_KM",
    "KNOWN_FLOODS",
    "LARGE_M3S",
    "MEASURED_ON",
    "MEDIUM_M3S",
    "REASONS",
    "Trust",
    "size_class",
    "trust",
]
