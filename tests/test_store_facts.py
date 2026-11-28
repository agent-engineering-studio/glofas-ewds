from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from glofas_ewds import Facts, GlofasEwdsError, Place, River, Run, Store, check_text
from glofas_ewds.store import MAX_RUNS, from_json, slug, stamp, to_json

TODAY = date(2023, 5, 15)
LAMONE = River(
    cell=(11.875, 44.275), size=49.2, distance_km=1.7, own_cell=(11.925, 44.275), own_size=50.4
)
T = {2: 49.2, 5: 76.6, 20: 112.1}


def _run(day: date, peak: float, over: int = 31) -> Run:
    high, low = (10.0, peak, 80.0, 30.0), (10.0, 20.0, None, 12.0)
    members = tuple(high if k < over else low for k in range(51))
    return Run(run=day, members=members, source="test forecast", fetched="2023-05-15T06:00Z")


def faenza() -> Place:
    history = {TODAY - timedelta(days=k): 2.0 + (k % 50) * 0.5 for k in range(1, 801)}
    history[TODAY - timedelta(days=1)] = 60.0
    return Place(
        id="faenza",
        name="Faenza",
        lon=11.88,
        lat=44.29,
        river=LAMONE,
        thresholds=dict(T),
        thresholds_source="test thresholds",
        history=history,
        history_source="test history",
        history_fetched="2023-05-15T05:00Z",
        runs=[_run(TODAY - timedelta(days=1), 140.0), _run(TODAY, 162.68)],
    )


@pytest.fixture
def store(tmp_path: Path) -> Store:
    found = Store(tmp_path)
    found.save(faenza())
    found.save(Place(id="gioia", name="Gioia del Colle", lon=16.92, lat=40.80))
    return found


def test_slug_and_stamp() -> None:
    assert slug("Campi Bisenzio") == "campi-bisenzio"
    assert slug("Galtellì / Orosei") == "galtelli-orosei"
    with pytest.raises(GlofasEwdsError, match="no id"):
        slug("—")
    assert stamp(datetime(2026, 11, 28, 16, 4, 59, tzinfo=UTC)) == "2026-11-28T16:04Z"


def test_a_place_survives_the_disk(store: Store) -> None:
    place = faenza()
    assert from_json(json.loads(json.dumps(to_json(place)))) == place
    assert store.load("faenza") == place
    assert store.load("Faenza").node == (11.825, 44.275)
    assert store.ids() == ["faenza", "gioia"]
    assert [p.id for p in store.places()] == ["faenza", "gioia"]
    assert store.load("gioia").node is None
    assert not list(store.folder.rglob("*.part"))


def test_an_unknown_place_names_the_known_ones(store: Store, tmp_path: Path) -> None:
    with pytest.raises(GlofasEwdsError, match="places: faenza, gioia"):
        store.load("roma")
    empty = Store(tmp_path / "nothing")
    assert empty.ids() == []
    assert empty.nearest(11.0, 44.0) is None
    with pytest.raises(GlofasEwdsError, match="glofas-ewds init"):
        empty.load("roma")


def test_nearest_place(store: Store) -> None:
    found = store.nearest(11.9, 44.3)
    assert found is not None
    assert found[0].id == "faenza"
    assert found[1] == pytest.approx(1.9, abs=0.2)


def test_runs_are_kept_newest_last_and_capped() -> None:
    place = Place(id="x", name="x", lon=0.0, lat=0.0)
    for k in range(MAX_RUNS + 3):
        place.add_run(_run(TODAY + timedelta(days=k), 10.0))
    place.add_run(_run(TODAY + timedelta(days=5), 99.0))
    assert len(place.runs) == MAX_RUNS
    assert place.runs[0].run == TODAY + timedelta(days=3)
    assert place.runs[-1].run == TODAY + timedelta(days=MAX_RUNS + 2)
    assert next(r for r in place.runs if r.run == TODAY + timedelta(days=5)).members[0][1] == 99.0


def test_places_say_how_old_their_data_are(store: Store) -> None:
    found = Facts(store, today=TODAY).places()
    assert found["count"] == 2
    first, second = found["places"]
    assert (first["id"], first["has_river"]) == ("faenza", True)
    assert (first["history_to"], first["history_age_days"]) == ("2023-05-14", 1)
    assert (first["forecast_run"], first["forecast_age_days"]) == ("2023-05-15", 0)
    assert (second["has_river"], second["history_age_days"], second["forecast_run"]) == (
        False,
        None,
        None,
    )


def test_river_facts_carry_the_trust_and_what_it_was_measured_on(store: Store) -> None:
    found = Facts(store, today=TODAY).river("faenza")
    assert found["river"] == {
        "cell_lon": 11.875,
        "cell_lat": 44.275,
        "distance_km": 1.7,
        "two_year_flow_m3s": 49.2,
        "in_the_cell_of_the_place": False,
        "flow_of_the_cell_of_the_place_m3s": 50.4,
    }
    assert found["thresholds_m3s"] == {"2": 49.2, "5": 76.6, "20": 112.1}
    trust = found["trust"]
    assert (trust["level"], trust["river_size"]) == ("poor", "small")
    assert [r["key"] for r in trust["reasons"]] == ["small_river", "other_cell"]
    record = trust["track_record"]
    assert (record["known_floods"], record["seen"]) == (16, 9)
    assert record["by_kind"] == {
        "long": {"known_floods": 5, "seen": 5},
        "flash": {"known_floods": 11, "seen": 4},
    }
    assert "reanalysis" in record["measured_on"]


def test_no_river_is_not_known_not_low(store: Store) -> None:
    facts = Facts(store, today=TODAY)
    river = facts.river("gioia")
    assert river["river"] is None
    assert river["thresholds_m3s"] is None
    assert (river["trust"]["level"], river["trust"]["track_record"]) == ("none", None)
    assert "not known" in river["note"]
    discharge = facts.discharge("gioia")
    assert (discharge["m3s"], discharge["day"], discharge["history"]) == (None, None, None)
    forecast = facts.forecast("gioia")
    assert (forecast["peak_m3s"], forecast["ensemble"], forecast["days"]) == (None, None, [])
    assert "not known" in forecast["note"]


def test_discharge_against_the_place_own_history(store: Store) -> None:
    found = Facts(store, today=TODAY).discharge("faenza")
    assert (found["day"], found["m3s"], found["age_days"]) == ("2023-05-14", 60.0, 1)
    assert found["history"]["days"] == 800
    assert found["history"]["max_m3s"] == 60.0
    assert found["share_of_days_below"] == 1.0
    assert found["reference_q90_m3s"] == 24.5
    assert found["ratio_to_reference"] == 2.45
    assert (found["return_period_years"], found["below_two_year_flow"]) == (2, False)
    assert (found["source"], found["fetched"]) == ("test history", "2023-05-15T05:00Z")
    assert "not an alert" in found["note"]


def test_a_short_history_has_no_reference(tmp_path: Path) -> None:
    place = faenza()
    place.history = {TODAY - timedelta(days=k): 5.0 for k in range(1, 30)}
    store = Store(tmp_path)
    store.save(place)
    found = Facts(store, today=TODAY).discharge("faenza")
    assert (found["m3s"], found["reference_q90_m3s"], found["ratio_to_reference"]) == (
        5.0,
        None,
        None,
    )
    assert found["return_period_years"] is None


def test_forecast_facts(store: Store) -> None:
    found = Facts(store, today=TODAY + timedelta(days=2)).forecast("faenza")
    assert (found["run"], found["age_days"]) == ("2023-05-15", 2)
    assert (found["peak_m3s"], found["peak_day"]) == (162.7, "2023-05-16")
    assert found["return_period_years"] == 20
    assert found["ensemble"] == {
        "level": "2-year flow",
        "level_m3s": 49.2,
        "members": 51,
        "members_over": 31,
        "share": 0.61,
    }
    assert (found["persistence"]["earlier_runs"], found["persistence"]["runs_in_a_row"]) == (1, 2)
    assert found["days"][1] == {
        "day": "2023-05-16",
        "control_m3s": 162.7,
        "min_m3s": 20.0,
        "median_m3s": 162.7,
        "max_m3s": 162.7,
    }
    assert found["days"][2]["min_m3s"] == 80.0  # the members without a value do not count
    assert "a forecast" in found["note"]


def test_one_run_alone_has_no_persistence(tmp_path: Path) -> None:
    place = faenza()
    place.runs = place.runs[-1:]
    store = Store(tmp_path)
    store.save(place)
    persistence = Facts(store, today=TODAY).forecast("faenza")["persistence"]
    assert (persistence["earlier_runs"], persistence["runs_in_a_row"]) == (0, None)
    assert "not known" in persistence["note"]


def test_a_forecast_without_thresholds_or_values_stays_unknown(tmp_path: Path) -> None:
    store = Store(tmp_path)
    bare = faenza()
    bare.thresholds = {}
    store.save(bare)
    found = Facts(store, today=TODAY).forecast("faenza")
    assert (found["peak_m3s"], found["return_period_years"], found["ensemble"]) == (
        162.7,
        None,
        None,
    )
    assert found["below_two_year_flow"] is None  # no thresholds: not known, not "below"
    empty = faenza()
    empty.runs = [Run(run=TODAY, members=((None, None),), source="s", fetched="f")]
    store.save(empty)
    found = Facts(store, today=TODAY).forecast("faenza")
    assert (found["run"], found["peak_m3s"]) == ("2023-05-15", None)
    assert found["days"][0]["median_m3s"] is None


def test_summary_is_the_three_and_a_faithful_text_passes(store: Store) -> None:
    facts = Facts(store, today=TODAY)
    found = facts.summary("faenza")
    assert set(found) == {"today", "river", "discharge", "forecast"}
    assert found["forecast"] == facts.forecast("faenza")
    text = (
        "The run of 15 May 2023 forecasts a peak of 162.7 m³/s on the 16th at Faenza, above "
        "the 20-year flow of 112.1 m³/s: 31 of 51 members reach the 2-year flow of 49.2. "
        "GloFAS saw 9 of 16 known floods on rivers this small."
    )
    assert check_text(text, found) == []
    assert check_text("A peak of 170 m³/s, 65 members.", found) == ["170", "65"]


def test_today_defaults_to_now(store: Store) -> None:
    assert Facts(store).today == datetime.now(UTC).date()
