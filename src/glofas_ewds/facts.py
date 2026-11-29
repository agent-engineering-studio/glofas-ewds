"""The numbers an assistant, or a page, may quote: each with its source and its age.

No network: everything is read from a :class:`~glofas_ewds.store.Store`.

Ask a language model "is the Lamone high?" and it answers with a number,
whether it has one or not. :class:`Facts` gives it the number. Every answer is
a plain dictionary, ready for JSON, that says which river cell it was read
from, where the data came from, when it was fetched and how many days old it
is, and how far GloFAS can be trusted on a river of that size. The model words
the answer; it does not compute it. This is what the command line and the
demo serve, and what an assistant or a tool server built on this package
should call::

    facts = Facts(Store("data/glofas-ewds"))
    facts.forecast("faenza")

* :meth:`Facts.places`: the places of the store, and how old their data are.
* :meth:`Facts.river`: the river cell of a place, and how far to trust it.
* :meth:`Facts.discharge`: the last day of discharge against the place's own history.
* :meth:`Facts.forecast`: the forecast peak, its return period, and what stands behind it.
* :meth:`Facts.summary`: all three, for one place.
* :meth:`Facts.check_text`: the numbers of a text that are in none of the facts of a place.

:data:`ANSWER_RULES` is the same rules written for whoever words an answer
from these facts: give it to the model as its instructions.

The rules every answer follows:

* ``None`` means not known, which is never "low" and never "no flood". A
  return period of ``None`` is "below the 2-year flow" only when
  ``below_two_year_flow`` is true; otherwise it could not be computed;
* m³/s are rounded to 0.1 and shares to 0.01: the model does not know more;
* a forecast is labelled as a forecast, with its run;
* nothing here is an alert. The alert is the bulletin of the civil protection.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any, Final

from glofas_ewds.credibility import credibility
from glofas_ewds.reference import MIN_REFERENCE_DAYS, discharge_ratio, percentile
from glofas_ewds.return_period import RETURN_PERIODS, flood_label
from glofas_ewds.store import Place, Run, Store
from glofas_ewds.text import check_text
from glofas_ewds.trust import KNOWN_FLOODS, MEASURED_ON, REASONS, trust

NOT_AN_ALERT: Final = (
    "model discharge, not an alert: the official alert is the bulletin of the civil protection"
)
NOT_KNOWN: Final = "not known (no data here): not the same as low"
A_FORECAST: Final = "a forecast, not a measurement: it can change with the next run"
DAILY_MEAN: Final = "the mean of a day on a 5 km cell: a peak of a few hours is not in it"

ANSWER_RULES: Final[str] = """\
River discharge from GloFAS 4, the global flood model of Copernicus, for the
places someone stored on this machine. The data are read from disk, not from
the network: they are as old as their last download.

Rules for whoever answers with these facts (Facts.places, Facts.river,
Facts.discharge, Facts.forecast, Facts.summary, Facts.check_text):

- Every number you give must come from a result of these functions. Do not
  estimate, add up, convert or extrapolate numbers yourself. A share is
  written as in the result (0.61), not turned into a percentage.
- Say how old the data are: each result has "age_days", "fetched" and
  "source". If the forecast run is more than a day old, say so first.
- null means not known. It is never "low" and never "no flood".
- The discharge is the mean of a day on a cell of about 5 km, from a model:
  it is not a gauge reading, and a flood of a few hours is not in it.
- "trust" says how far GloFAS can be trusted on a river of that size, with
  the known floods it saw ("track_record"). Those counts are of the
  reanalysis, not of the forecasts issued at the time: quote them as such.
  If the level is "poor" or "none", say it before any number.
- "forecast" is a forecast: present it as one, with its run. "ensemble" is
  how many of the members reach the 2-year flow; "persistence" is how many
  runs in a row forecast it, or null when no earlier run is stored. They
  are facts about the forecast, not a probability of flooding.
- "return_period_years" is the longest official GloFAS threshold the value
  reaches (2, 5 or 20 years), in the model's own world. When it is null,
  read "below_two_year_flow": true is below the 2-year flow, null is not
  known.
- Before answering, pass your text to Facts.check_text: every number it
  lists in "not_in_the_facts" is one you must remove or correct.
- Nothing here is an alert. The official alert is the bulletin of the civil
  protection. For danger to people, point to it and to 112.

Data: GloFAS, Copernicus Emergency Management Service (CEMS), served by the
Early Warning Data Store or by Open-Meteo: each result names which.
"""
"""The rules for whoever words an answer from :class:`Facts`.

Meant for whoever builds an assistant, or a tool server, on the functions of
this package: pass it to the model as its instructions (the system prompt, or
the instructions of the server), and expose each method of :class:`Facts` as
a tool of the same name.
"""


def _q(value: float | None, digits: int = 1) -> float | None:
    return None if value is None else round(float(value), digits)


def _age(day: date | None, today: date) -> int | None:
    return None if day is None else (today - day).days


def _thresholds(place: Place) -> dict[str, float | None]:
    return {str(y): _q(place.thresholds.get(y)) for y in RETURN_PERIODS}


def _where(place: Place) -> dict[str, Any]:
    return {"id": place.id, "name": place.name, "lon": place.lon, "lat": place.lat}


def _members(run: Run) -> list[list[float]]:
    return [[float("nan") if v is None else v for v in m] for m in run.members]


class Facts:
    """Answers about the places of a store, as dictionaries of facts."""

    def __init__(self, store: Store, *, today: date | None = None) -> None:
        self.store = store
        self._today = today

    @property
    def today(self) -> date:
        """The day ages are counted from (UTC), unless one was given."""
        return self._today or datetime.now(UTC).date()

    def places(self) -> dict[str, Any]:
        """The places of the store: where, whether a river was found, how old the data are."""
        out = []
        for place in self.store.places():
            last = max(place.history) if place.history else None
            run = place.runs[-1].run if place.runs else None
            out.append(
                {
                    **_where(place),
                    "has_river": place.river is not None,
                    "history_to": None if last is None else last.isoformat(),
                    "history_age_days": _age(last, self.today),
                    "forecast_run": None if run is None else run.isoformat(),
                    "forecast_age_days": _age(run, self.today),
                }
            )
        return {"today": self.today.isoformat(), "count": len(out), "places": out}

    def river(self, place_id: str) -> dict[str, Any]:
        """The river cell of a place, its official thresholds, and how far to trust it."""
        return self.river_of(self.store.load(place_id))

    def river_of(self, place: Place) -> dict[str, Any]:
        """:meth:`river` for a place that is not in the store (:func:`glofas_ewds.local.locate`)."""
        river = place.river
        found = trust(river)
        by_kind = KNOWN_FLOODS.get(found.size, {})
        return {
            "place": _where(place),
            "river": None
            if river is None
            else {
                "cell_lon": river.cell[0],
                "cell_lat": river.cell[1],
                "distance_km": _q(river.distance_km),
                "two_year_flow_m3s": _q(river.size),
                "in_the_cell_of_the_place": not river.moved,
                "flow_of_the_cell_of_the_place_m3s": _q(river.own_size),
            },
            "thresholds_m3s": _thresholds(place) if river is not None else None,
            "thresholds_source": place.thresholds_source,
            "trust": {
                "level": found.level,
                "river_size": found.size,
                "reasons": [{"key": r, "text": REASONS[r]} for r in found.reasons],
                "track_record": None
                if river is None
                else {
                    "river_size": found.size,
                    "known_floods": found.known,
                    "seen": found.seen,
                    "by_kind": {
                        kind: {"known_floods": known, "seen": seen}
                        for kind, (seen, known) in by_kind.items()
                    },
                    "measured_on": MEASURED_ON,
                },
            },
            "note": NOT_KNOWN if river is None else DAILY_MEAN,
        }

    def discharge(self, place_id: str) -> dict[str, Any]:
        """The last day of discharge of a place's river, against its own history."""
        place = self.store.load(place_id)
        return self._discharge(place)

    def _discharge(self, place: Place) -> dict[str, Any]:
        out: dict[str, Any] = {
            "place": _where(place),
            "day": None,
            "m3s": None,
            "age_days": None,
            "history": None,
            "share_of_days_below": None,
            "reference_q90_m3s": None,
            "ratio_to_reference": None,
            "return_period_years": None,
            "below_two_year_flow": None,
            "thresholds_m3s": _thresholds(place),
            "source": place.history_source,
            "fetched": place.history_fetched,
            "note": NOT_KNOWN,
        }
        if not place.history:
            return out
        day = max(place.history)
        value = place.history[day]
        values = list(place.history.values())
        reference = percentile(values, 0.9) if len(values) >= MIN_REFERENCE_DAYS else None
        ratio = discharge_ratio(value, reference)
        two_year = place.thresholds.get(RETURN_PERIODS[0])
        # The label needs no history: the value against the thresholds of its cell.
        label = (
            flood_label(value / two_year, two_year, place.thresholds)
            if two_year is not None and two_year > 0
            else None
        )
        out |= {
            "day": day.isoformat(),
            "m3s": _q(value),
            "age_days": _age(day, self.today),
            "history": {
                "from": min(place.history).isoformat(),
                "to": day.isoformat(),
                "days": len(values),
                "min_m3s": _q(min(values)),
                "median_m3s": _q(percentile(values, 0.5)),
                "max_m3s": _q(max(values)),
            },
            "share_of_days_below": _q(sum(v < value for v in values) / len(values), 2),
            "reference_q90_m3s": _q(reference),
            "ratio_to_reference": _q(ratio, 2),
            "return_period_years": None if label is None else label.years,
            "below_two_year_flow": None if label is None else label.years is None,
            "note": f"{DAILY_MEAN}; {NOT_AN_ALERT}",
        }
        return out

    def forecast(self, place_id: str) -> dict[str, Any]:
        """The forecast peak of a place's river, its return period and what stands behind it."""
        place = self.store.load(place_id)
        return self._forecast(place)

    def _forecast(self, place: Place) -> dict[str, Any]:
        out: dict[str, Any] = {
            "place": _where(place),
            "run": None,
            "age_days": None,
            "peak_m3s": None,
            "peak_day": None,
            "return_period_years": None,
            "below_two_year_flow": None,
            "thresholds_m3s": _thresholds(place),
            "ensemble": None,
            "persistence": None,
            "days": [],
            "source": None,
            "fetched": None,
            "note": NOT_KNOWN,
        }
        if not place.runs:
            return out
        latest = place.runs[-1]
        members = _members(latest)
        out |= {
            "run": latest.run.isoformat(),
            "age_days": _age(latest.run, self.today),
            "source": latest.source,
            "fetched": latest.fetched,
            "days": _days(latest),
            "note": f"{A_FORECAST}; {NOT_AN_ALERT}",
        }
        control = [v for v in latest.members[0] if v is not None] if latest.members else []
        if not control:
            return out
        peak = max(control)
        lead = next(i for i, v in enumerate(latest.members[0]) if v == peak)
        out |= {
            "peak_m3s": _q(peak),
            "peak_day": date.fromordinal(latest.run.toordinal() + lead).isoformat(),
        }
        found = credibility(
            members,
            latest.run,
            place.thresholds,
            previous=[(r.run, _members(r)) for r in place.runs],
        )
        if found is None:
            return out
        out |= {
            "return_period_years": found.years,
            "below_two_year_flow": found.years is None,
            "ensemble": {
                "level": "2-year flow",
                "level_m3s": _q(found.level),
                "members": found.members,
                "members_over": found.members_over,
                "share": _q(found.share, 2),
            },
            "persistence": {
                "earlier_runs": found.earlier_runs,
                "runs_in_a_row": found.runs_in_a_row,
                "note": "runs in a row, ending with this one, that reach the 2-year flow"
                if found.runs_in_a_row is not None
                else "not known: no earlier run is stored",
            },
        }
        return out

    def summary(self, place_id: str) -> dict[str, Any]:
        """Everything about one place: its river, the last discharge, the forecast."""
        place = self.store.load(place_id)
        return {
            "today": self.today.isoformat(),
            "river": self.river_of(place),
            "discharge": self._discharge(place),
            "forecast": self._forecast(place),
        }

    def check_text(self, place_id: str, text: str) -> dict[str, Any]:
        """Check a text written about a place against all the facts of that place.

        The numbers of ``text`` that are in none of the facts of
        :meth:`summary` (see :func:`glofas_ewds.text.check_text` for how a
        number is matched). ``faithful`` is true when every number is a fact::

            {"place": "faenza", "not_in_the_facts": ["170"], "faithful": False}

        Raises :class:`~glofas_ewds.errors.GlofasEwdsError` when the store has
        no such place.
        """
        unknown = check_text(text, self.summary(place_id))
        return {"place": place_id, "not_in_the_facts": unknown, "faithful": not unknown}


def _days(run: Run) -> list[dict[str, Any]]:
    """Each lead time of a run: its day, the control run, and the spread of the members."""
    leads = max((len(m) for m in run.members), default=0)
    out = []
    for k in range(leads):
        column = [m[k] for m in run.members if k < len(m)]
        known = [v for v in column if v is not None]
        control = run.members[0][k] if k < len(run.members[0]) else None
        out.append(
            {
                "day": date.fromordinal(run.run.toordinal() + k).isoformat(),
                "control_m3s": _q(control),
                "min_m3s": _q(min(known)) if known else None,
                "median_m3s": _q(percentile(known, 0.5)),
                "max_m3s": _q(max(known)) if known else None,
            }
        )
    return out


__all__ = ["ANSWER_RULES", "A_FORECAST", "DAILY_MEAN", "NOT_AN_ALERT", "NOT_KNOWN", "Facts"]
