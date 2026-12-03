"""The reforecast-skill benchmark on synthetic EWDS files: fetch, shard, score."""

from __future__ import annotations

import calendar
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import netCDF4
import numpy as np
import pytest
from conftest import LATS, LONS, write_history

from benchmarks import skill as bench
from glofas_ewds.request import REFORECAST_DATASET

#: A flood on the conftest grid: its river cell (11.925, 44.275) has a
#: 2-year flow of 10 m³/s.
FLOOD: dict[str, Any] = {
    "id": "lamone-2014",
    "kind": "long",
    "start": "2014-11-12",
    "end": "2014-11-13",
    "river_cell": [11.925, 44.275],
    "thresholds_m3s": {"2": 10.0, "5": 20.0, "20": 40.0},
}
RUNS = [date(2014, 11, 10), date(2014, 11, 13)]


class EwdsFiles:
    """A retriever that writes a reforecast or a history file for each request."""

    def __init__(self) -> None:
        self.asked: list[str] = []

    def retrieve(self, name: str, request: dict[str, Any], target: str) -> None:
        self.asked.append(request["product_type"][0])
        if name == REFORECAST_DATASET:
            ensemble = request["product_type"] == ["ensemble_perturbed_reforecast"]
            _reforecast(Path(target), members=10 if ensemble else 1)
        else:
            year, month = int(request["year"][0]), int(request["month"][0])
            days = [date(year, month, int(d)) for d in request["day"]]
            # The river at 5 m³/s, over the 2-year flow on 12 and 13 November.
            values = [[[15.0 if d.day in (12, 13) and month == 11 else 5.0] * 2] * 2 for d in days]
            write_history(Path(target), days, values)


def _reforecast(path: Path, *, members: int) -> None:
    """Two runs, 7 leads; members 0-4 at 12 m³/s from lead 3 on, the rest at 1."""
    values = np.full((2, members, 7, 2, 2), 1.0, dtype="f4")
    values[:, :5, 2:] = 12.0
    with netCDF4.Dataset(path, "w") as ds:
        for name, size in zip(
            ("forecast_reference_time", "number", "step", "latitude", "longitude"),
            values.shape,
            strict=True,
        ):
            ds.createDimension(name, size)
        ds.createVariable("latitude", "f8", ("latitude",))[:] = LATS
        ds.createVariable("longitude", "f8", ("longitude",))[:] = LONS
        t = ds.createVariable("forecast_reference_time", "i8", ("forecast_reference_time",))
        t.units = "seconds since 1970-01-01"
        t[:] = [calendar.timegm(datetime(r.year, r.month, r.day).timetuple()) for r in RUNS]
        ds.createVariable(
            "dis24", "f4", ("forecast_reference_time", "number", "step", "latitude", "longitude")
        )[:] = values


@pytest.fixture
def found() -> dict[str, dict[str, Any]]:
    return bench.cells([FLOOD, {"river_cell": None, "thresholds_m3s": {}}])


def test_cells_and_their_box(found: dict[str, dict[str, Any]]) -> None:
    assert list(found) == ["11.925,44.275"]
    cell = found["11.925,44.275"]
    assert (cell["node"], cell["size"]) == ((11.875, 44.275), "small")
    assert bench.area(found) == (44.375, 11.825, 44.175, 12.025)


def test_run_days_drop_the_days_a_year_does_not_have() -> None:
    assert bench.run_days(2003, 2, ["27", "29", "03"]) == ["03", "27"]
    assert bench.run_days(2004, 2, ["29"]) == ["29"]


def test_fetch_month_keeps_probabilities_and_the_reanalysis(
    found: dict[str, dict[str, Any]], tmp_path: Path
) -> None:
    ewds = EwdsFiles()
    part = bench.fetch_month(2014, 11, found, tmp_path, client=ewds, offered=["10", "13", "31"])
    assert ewds.asked[:2] == ["control_reforecast", "ensemble_perturbed_reforecast"]
    assert not list(tmp_path.glob("*.nc"))  # the files are gone
    runs = part["11.925,44.275"]["runs"]
    assert list(runs) == ["2014-11-10", "2014-11-13"]
    first = runs["2014-11-10"]
    assert first["members"] == 11
    assert first["2"] == [0.0, 0.0, *[round(6 / 11, 4)] * 5]
    assert first["20"] == [0.0] * 7
    days = part["11.925,44.275"]["days"]
    assert days["2014-11-12"] == 15.0
    assert days["2014-12-07"] == 5.0  # the month and the 7 days after it


def test_score_and_table(found: dict[str, dict[str, Any]], tmp_path: Path) -> None:
    part = bench.fetch_month(2014, 11, found, tmp_path, client=EwdsFiles(), offered=["10", "13"])
    (tmp_path / "2014-11.json").write_text(json.dumps(part))
    data = bench.load(tmp_path)
    out = bench.results(found, data, [FLOOD])
    assert (out["cells"], out["runs"], out["first_run"]) == (1, 2, "2014-11-10")
    small = out["by_size"]["small"]
    assert list(small) == [str(k) for k in range(1, 8)]
    # Lead 3 of the run of the 10th is the 12th: 6 of 11 over, and it happened.
    lead3 = small["3"]
    assert (lead3["forecasts"], lead3["events"], lead3["hits"]) == (2, 1, 1)
    assert lead3["false_alarms"] == 1  # the run of the 13th, lead 3: the 15th
    assert out["by_size"]["large"] == {}
    flood = out["floods"][0]
    # Lead 1: runs of the 12th and 13th; only the 13th is a run, at 0.
    assert flood["best_probability"]["1"] == 0.0
    assert flood["best_probability"]["3"] == round(6 / 11, 4)
    assert flood["warned"]["2"] is None  # no run 1 day before a flood day
    assert out["floods_warned"]["long"]["3"] == [1, 1]
    text = bench.table(out)
    assert "| small | 3 | 2 | 1 | 1.00 | 0.50 |" in text
    assert "| long: warned of those with a run | 0 of 1 | - | 1 of 1 |" in text


def test_flood_warnings_skip_floods_without_runs() -> None:
    assert bench.flood_warnings([FLOOD], {}) == []
    assert bench.flood_warnings([{**FLOOD, "river_cell": None}], {}) == []
    far = {"11.925,44.275": {"runs": {"2010-01-01": {"2": [0.1]}}, "days": {}}}
    assert bench.flood_warnings([FLOOD], far) == []


def test_the_command_line(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(bench, "RECORDED", tmp_path / "floods.json")
    monkeypatch.setattr(bench, "RESULTS", tmp_path / "skill.json")
    (tmp_path / "floods.json").write_text(json.dumps({"floods": [FLOOD]}))
    assert bench.main(["score", "--data", str(tmp_path)]) == 1
    assert "no shards" in capsys.readouterr().out
    shards = tmp_path / "reforecast-skill"
    shards.mkdir()
    part = bench.fetch_month(
        2014, 11, bench.cells([FLOOD]), tmp_path, client=EwdsFiles(), offered=["10"]
    )
    (shards / "2014-11.json").write_text(json.dumps(part))
    assert bench.main(["score", "--data", str(tmp_path), "--check"]) == 1
    assert bench.main(["score", "--data", str(tmp_path), "--write"]) == 0
    assert bench.main(["score", "--data", str(tmp_path), "--check"]) == 0
    with pytest.raises(SystemExit):
        bench.main(["fetch", "--year", "2014", "--months", "0-3"])
    assert bench._months("10-12") == [10, 11, 12]
    assert bench._months("4") == [4]


def test_the_box_is_around_all_cells() -> None:
    many = bench.cells(
        [
            {**FLOOD, "river_cell": [7.875, 46.075]},
            {**FLOOD, "river_cell": [16.825, 40.375], "thresholds_m3s": {"2": 500.0}},
        ]
    )
    assert bench.area(many) == (46.175, 7.775, 40.275, 16.925)
    assert {c["size"] for c in many.values()} == {"small", "large"}
    assert date(2014, 11, 10) + timedelta(days=2) == date(2014, 11, 12)
