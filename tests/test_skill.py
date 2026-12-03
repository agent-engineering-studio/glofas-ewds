from __future__ import annotations

import calendar
from datetime import date, datetime
from pathlib import Path

import netCDF4
import numpy as np
import pytest
from conftest import LATS, LONS, FakeRetriever

from glofas_ewds import (
    REFORECAST_YEARS,
    GlofasEwdsError,
    download_reforecast,
    reforecast_members,
    reforecast_request,
)
from glofas_ewds.skill import Band, by_lead, pairs, score

#: The node whose cell is (11.925, 44.275) in the conftest grid.
NODE = (11.875, 44.275)
RUNS = [date(2014, 11, 10), date(2014, 11, 13)]


# --- scoring -------------------------------------------------------------------


def test_score_counts_the_contingency_table_and_the_brier_score() -> None:
    data = [(0.9, True), (0.6, False), (0.2, True), (0.0, False), (1.0, True)]
    s = score(data)
    assert (s.forecasts, s.events) == (5, 3)
    assert (s.hits, s.misses, s.false_alarms, s.correct_negatives) == (2, 1, 1, 1)
    assert s.hit_rate == pytest.approx(2 / 3)
    assert s.false_alarm_ratio == pytest.approx(1 / 3)
    brier = (0.01 + 0.36 + 0.64 + 0 + 0) / 5
    assert s.brier == pytest.approx(brier)
    assert s.base_rate == pytest.approx(0.6)
    assert s.brier_skill == pytest.approx(1 - brier / (0.6 * 0.4))


def test_the_reliability_diagram_puts_one_in_the_last_band() -> None:
    s = score([(0.05, False), (0.08, True), (0.95, True), (1.0, True)], bins=10)
    assert len(s.reliability) == 10
    first, last = s.reliability[0], s.reliability[-1]
    assert (first.forecasts, first.observed_frequency) == (2, 0.5)
    assert first.mean_probability == pytest.approx(0.065)
    assert (last.low, last.high, last.forecasts, last.observed_frequency) == (0.9, 1.0, 2, 1.0)
    assert s.reliability[4] == Band(0.4, 0.5, 0, None, None)


def test_nothing_to_measure_is_none_never_zero() -> None:
    empty = score([])
    assert (empty.forecasts, empty.hit_rate, empty.false_alarm_ratio) == (0, None, None)
    assert (empty.brier, empty.brier_skill, empty.base_rate) == (None, None, None)
    quiet = score([(0.1, False), (0.2, False)])
    assert quiet.hit_rate is None  # no event: nothing to detect
    assert quiet.false_alarm_ratio is None  # no warning
    assert quiet.brier_skill is None  # base rate 0: nothing to beat
    assert quiet.brier == pytest.approx(0.025)


def test_score_refuses_what_is_not_a_probability() -> None:
    with pytest.raises(ValueError, match="between 0 and 1"):
        score([(1.2, True)])
    with pytest.raises(ValueError, match="warn_at"):
        score([], warn_at=0)
    with pytest.raises(ValueError, match="one band"):
        score([], bins=0)


def test_as_dict_rounds_and_carries_the_base_rate() -> None:
    out = score([(2 / 3, True), (0.0, False), (0.1, False)]).as_dict()
    assert out["base_rate"] == 0.333
    assert out["brier"] == round(((1 / 3) ** 2 + 0.01) / 3, 3)
    assert out["reliability"][6]["mean_probability"] == 0.667
    assert out["hit_rate"] == 1.0


def test_pairs_set_each_lead_against_its_day() -> None:
    # Three members, three lead times: day 1 nobody over 10, day 2 two of
    # three, day 3 all; the reanalysis is over on days 2 and 3 only.
    members = [[1.0, 12.0, 20.0], [2.0, 11.0, 30.0], [3.0, 4.0, np.nan]]
    run = date(2014, 11, 10)
    history = {date(2014, 11, 10): 5.0, date(2014, 11, 11): 15.0, date(2014, 11, 12): 18.0}
    got = pairs(members, run, history, 10.0)
    assert [(lead, round(p, 3), o) for lead, p, o in got] == [
        (1, 0.0, False),
        (2, 0.667, True),
        (3, 1.0, True),  # the masked member does not vote
    ]


def test_pairs_leave_out_what_is_not_known() -> None:
    members = [[1.0, 12.0, np.nan]]
    run = date(2014, 11, 10)
    assert pairs(members, run, {date(2014, 11, 10): 5.0}, 10.0) == [(1, 0.0, False)]
    assert pairs(members, run, {date(2014, 11, 12): 5.0}, 10.0) == []  # lead 3 all masked
    assert pairs(members, run, {date(2014, 11, 10): float("nan")}, 10.0) == []
    assert pairs(members, run, {date(2014, 11, 10): 5.0}, None) == []


def test_by_lead_scores_each_lead_apart() -> None:
    table = by_lead([(2, 0.9, True), (1, 0.1, False), (2, 0.2, False), (1, 0.7, True)])
    assert list(table) == [1, 2]
    assert (table[1].hits, table[2].hits, table[2].correct_negatives) == (1, 1, 1)


# --- the EWDS: request, download, reader --------------------------------------


def test_reforecast_request_is_what_the_ewds_wants() -> None:
    req = reforecast_request(2014, 11, ["10", "13"], lead_days=3)
    assert req["product_type"] == ["ensemble_perturbed_reforecast"]
    assert (req["hyear"], req["hmonth"], req["hday"]) == (["2014"], ["11"], ["10", "13"])
    assert req["leadtime_hour"] == ["24", "48", "72"]
    assert req["system_version"] == ["version_4_0"]
    control = reforecast_request(2003, 1, ["02"], product="control_reforecast")
    assert control["product_type"] == ["control_reforecast"]
    first, last = REFORECAST_YEARS
    for year in (first - 1, last + 1):
        with pytest.raises(ValueError, match="2003 to 2023"):
            reforecast_request(year, 1, ["02"])


def test_a_month_of_reforecasts_is_downloaded_once(
    tmp_path: Path, retriever: FakeRetriever
) -> None:
    for _ in range(2):
        ensemble = download_reforecast(tmp_path, 2014, 11, ["10", "13"], client=retriever)
    control = download_reforecast(
        tmp_path, 2014, 11, ["10", "13"], client=retriever, ensemble=False
    )
    assert ensemble.name == "glofas_reforecast_ensemble_201411_10-13.nc"
    assert control.name == "glofas_reforecast_control_201411_10-13.nc"
    assert [name for name, _ in retriever.calls] == ["cems-glofas-reforecast"] * 2
    assert retriever.calls[1][1]["product_type"] == ["control_reforecast"]


def _write_reforecast(path: Path, *, members: bool = True, time_name: str = "time") -> None:
    """Two runs, two members, three lead times on the conftest grid."""
    values = np.arange(2 * 2 * 3 * 2 * 2, dtype="f4").reshape(2, 2, 3, 2, 2)  # run, mem, lead
    values[1, :, :, 1, 1] = -9999.0  # the second run is masked on the node's cell
    dims = [time_name, "number", "step", "latitude", "longitude"]
    if not members:
        values, dims = values[:, 0], [time_name, "step", "latitude", "longitude"]
    with netCDF4.Dataset(path, "w") as ds:
        for name, size in zip(dims, values.shape, strict=True):
            ds.createDimension(name, size)
        ds.createVariable("latitude", "f8", ("latitude",))[:] = LATS
        ds.createVariable("longitude", "f8", ("longitude",))[:] = LONS
        t = ds.createVariable(time_name, "i8", (time_name,))
        t.units = "seconds since 1970-01-01"
        t[:] = [calendar.timegm(datetime(r.year, r.month, r.day).timetuple()) for r in RUNS]
        v = ds.createVariable("dis24", "f4", tuple(dims), fill_value=-9999.0)
        v[:] = np.ma.masked_equal(values, -9999.0)


def test_reforecast_members_reads_each_run_under_its_day(tmp_path: Path) -> None:
    path = tmp_path / "r.nc"
    _write_reforecast(path, time_name="forecast_reference_time")
    got = reforecast_members(path, [NODE, (20.0, 40.0)])
    assert list(got) == [NODE]  # outside the file: left out
    assert list(got[NODE]) == [RUNS[0]]  # the second run is masked there
    first = got[NODE][RUNS[0]]
    assert first.shape == (2, 3)
    # value at (run 0, member m, lead k, lat 1, lon 1) = ((m*3 + k)*2 + 1)*2 + 1
    assert first[1].tolist() == [15.0, 19.0, 23.0]


def test_a_control_file_of_reforecasts_is_one_member(tmp_path: Path) -> None:
    path = tmp_path / "c.nc"
    _write_reforecast(path, members=False)
    got = reforecast_members(path, [(11.825, 44.275)])  # the cell (11.875, 44.275): never masked
    assert [v.shape for v in got[(11.825, 44.275)].values()] == [(1, 3), (1, 3)]


def test_a_reforecast_file_without_run_days_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "x.nc"
    with netCDF4.Dataset(path, "w") as ds:
        for name, size in (("step", 2), ("latitude", 2), ("longitude", 2)):
            ds.createDimension(name, size)
        ds.createVariable("latitude", "f8", ("latitude",))[:] = LATS
        ds.createVariable("longitude", "f8", ("longitude",))[:] = LONS
        ds.createVariable("dis24", "f4", ("step", "latitude", "longitude"))[:] = 1.0
    with pytest.raises(GlofasEwdsError, match="day of each run"):
        reforecast_members(path, [NODE])


def test_a_reforecast_file_of_one_run_reads_its_scalar_day(tmp_path: Path) -> None:
    path = tmp_path / "one.nc"
    with netCDF4.Dataset(path, "w") as ds:
        for name, size in (("step", 2), ("latitude", 2), ("longitude", 2)):
            ds.createDimension(name, size)
        ds.createVariable("latitude", "f8", ("latitude",))[:] = LATS
        ds.createVariable("longitude", "f8", ("longitude",))[:] = LONS
        t = ds.createVariable("forecast_reference_time", "i8", ())
        t.units = "days since 2014-11-10"
        t.assignValue(0)
        ds.createVariable("dis24", "f4", ("step", "latitude", "longitude"))[:] = 7.0
    got = reforecast_members(path, [NODE])
    assert list(got[NODE]) == [RUNS[0]]
    assert got[NODE][RUNS[0]].tolist() == [[7.0, 7.0]]


def test_an_old_unnamed_layout_is_not_a_reforecast(tmp_path: Path) -> None:
    path = tmp_path / "old.nc"
    with netCDF4.Dataset(path, "w") as ds:
        for name, size in (("a", 2), ("b", 1), ("latitude", 2), ("longitude", 2)):
            ds.createDimension(name, size)
        ds.createVariable("latitude", "f8", ("latitude",))[:] = LATS
        ds.createVariable("longitude", "f8", ("longitude",))[:] = LONS
        ds.createVariable("dis24", "f4", ("a", "b", "latitude", "longitude"))[:] = 1.0
    with pytest.raises(GlofasEwdsError, match="dimensions"):
        reforecast_members(path, [NODE])
