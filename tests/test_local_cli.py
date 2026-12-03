from __future__ import annotations

import io
import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import netCDF4
import numpy as np
import pytest
from conftest import write_cube, write_history

from glofas_ewds import GlofasEwdsError, Place, River, Store, cli, local, openmeteo
from glofas_ewds.thresholds import threshold_file_name

TODAY = date(2026, 11, 28)
NOW = datetime(2026, 11, 28, 15, 4, tzinfo=UTC)
#: A place in the corner of the conftest grid: its river cell is (11.925, 44.275).
PLACE = ("Faenza", 11.93, 44.28)
NODE = (11.875, 44.275)


def write_thresholds(folder: Path, *, river: float = 49.2) -> dict[int, Path]:
    files = local.threshold_files(folder)
    for years, path in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with netCDF4.Dataset(path, "w") as ds:
            ds.createDimension("lat", 3)
            ds.createDimension("lon", 3)
            ds.createVariable("lat", "f8", ("lat",))[:] = [44.325, 44.275, 44.225]
            ds.createVariable("lon", "f8", ("lon",))[:] = [11.875, 11.925, 11.975]
            v = ds.createVariable("rl", "f4", ("lat", "lon"), fill_value=-9999.0)
            grid = np.full((3, 3), 1.0)
            grid[1, 1] = river * years / 2
            v[:] = grid
    return files


def answer(nodes: int, days: list[str], **series: list[float | None]) -> Any:
    point = {"daily": {"time": days, **series}}
    return point if nodes == 1 else [point] * nodes


class FakeOpenMeteo:
    """Answers a history with a flat series and a forecast with three members."""

    def __init__(self) -> None:
        self.urls: list[str] = []

    def __call__(self, url: str) -> Any:
        self.urls.append(url)
        count = url.split("longitude=")[1].split("&")[0].count(",") + 1
        if "forecast_days" in url:
            days = [(TODAY + timedelta(days=k)).isoformat() for k in range(3)]
            return answer(
                count,
                days,
                river_discharge=[10.0, 60.0, 20.0],
                river_discharge_member01=[10.0, 70.0, None],
                river_discharge_member02=[None, None, None],
                river_discharge_member03=[9.0, 12.0, 11.0],
            )
        start = date.fromisoformat(url.split("start_date=")[1].split("&")[0])
        end = date.fromisoformat(url.split("end_date=")[1].split("&")[0])
        days = [(start + timedelta(days=k)).isoformat() for k in range((end - start).days + 1)]
        values: list[float | None] = [5.0] * len(days)
        values[0] = None
        return answer(count, days, river_discharge=values)


def test_data_folder(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("DATA_ROOT", raising=False)
    monkeypatch.delenv("GLOFAS_EWDS_DATA_DIR", raising=False)
    assert local.data_folder() == Path.home() / ".cache" / "glofas-ewds"
    monkeypatch.setenv("DATA_ROOT", str(tmp_path))
    assert local.data_folder() == tmp_path / "glofas-ewds"
    assert local.data_folder(tmp_path / "mine") == tmp_path / "mine"
    monkeypatch.setenv("GLOFAS_EWDS_DATA_DIR", str(tmp_path / "alone"))
    assert local.DATA_DIR == "GLOFAS_EWDS_DATA_DIR"
    assert local.data_folder() == tmp_path / "alone"
    assert local.data_folder(tmp_path / "mine") == tmp_path / "mine"


def test_thresholds_are_downloaded_once_and_never_half(tmp_path: Path) -> None:
    asked: list[str] = []

    def opener(url: str) -> io.BytesIO:
        asked.append(url)
        return io.BytesIO(b"netcdf")

    files = local.download_thresholds(tmp_path, opener=opener)
    assert [p.name for p in files.values()] == [threshold_file_name(y) for y in (2, 5, 20)]
    assert all(p.read_bytes() == b"netcdf" for p in files.values())
    assert len(asked) == 3
    local.download_thresholds(tmp_path, opener=opener)
    assert len(asked) == 3

    def broken(url: str) -> io.BytesIO:
        raise OSError("no route")

    with pytest.raises(GlofasEwdsError, match="was not downloaded: no route"):
        local.download_thresholds(tmp_path / "other", opener=broken)
    assert not list((tmp_path / "other").rglob("*.nc*"))


def test_locate_finds_the_river_and_its_thresholds(tmp_path: Path) -> None:
    files = write_thresholds(tmp_path)
    place = local.locate(*PLACE, files)
    assert (place.id, place.name) == ("faenza", "Faenza")
    assert place.river is not None
    assert place.river.cell == (11.925, 44.275)
    assert place.river.size == pytest.approx(49.2)
    assert place.node == NODE
    assert place.thresholds == {
        2: pytest.approx(49.2),
        5: pytest.approx(123.0),
        20: pytest.approx(492.0),
    }
    assert place.thresholds_source == local.THRESHOLDS_SOURCE
    nowhere = local.locate("Nowhere", 2.0, 2.0, files, place_id="n")
    assert (nowhere.id, nowhere.river, nowhere.thresholds, nowhere.node) == ("n", None, {}, None)


def test_open_meteo_fills_history_and_forecast(tmp_path: Path) -> None:
    files = write_thresholds(tmp_path)
    places = [local.locate(*PLACE, files), local.locate("Nowhere", 2.0, 2.0, files)]
    fetch = FakeOpenMeteo()
    filled = local.fill_from_open_meteo(places, today=TODAY, years=1, fetch=fetch, now=NOW)
    assert filled == {"history": 1, "forecast": 1}
    place = places[0]
    assert len(fetch.urls) == 2
    assert "start_date=2025-11-28&end_date=2026-11-27" in fetch.urls[0]
    assert "models=seamless_v4" in fetch.urls[0]
    assert "longitude=11.875&latitude=44.275" in fetch.urls[0]
    assert "models=forecast_v4" in fetch.urls[1]
    assert "ensemble=true" in fetch.urls[1]
    assert len(place.history) == 364  # the first day had no value
    assert max(place.history) == TODAY - timedelta(days=1)
    assert (place.history_source, place.history_fetched) == (
        local.OPEN_METEO_HISTORY,
        "2026-11-28T15:04Z",
    )
    run = place.runs[-1]
    assert run.run == TODAY
    # The control first; the member with no value at all is dropped.
    assert run.members == ((10.0, 60.0, 20.0), (10.0, 70.0, None), (9.0, 12.0, 11.0))
    assert run.source == local.OPEN_METEO_FORECAST
    assert places[1].history == {}
    assert places[1].runs == []


def test_a_second_fill_asks_only_for_the_days_after_the_last(tmp_path: Path) -> None:
    files = write_thresholds(tmp_path)
    place = local.locate(*PLACE, files)
    place.history = {TODAY - timedelta(days=10): 3.0}
    fetch = FakeOpenMeteo()
    local.fill_from_open_meteo([place], today=TODAY, fetch=fetch, now=NOW)
    assert "start_date=2026-11-19&end_date=2026-11-27" in fetch.urls[0]
    place.history[TODAY - timedelta(days=1)] = 4.0
    fetch = FakeOpenMeteo()
    local.fill_from_open_meteo([place], today=TODAY, fetch=fetch, now=NOW)
    assert len(fetch.urls) == 1  # nothing to add to the history: the forecast alone
    fetch = FakeOpenMeteo()
    assert local.fill_from_open_meteo([place], today=TODAY, history=False, fetch=fetch) == {
        "history": 0,
        "forecast": 1,
    }


def test_open_meteo_history_never_starts_before_1997(tmp_path: Path) -> None:
    place = local.locate(*PLACE, write_thresholds(tmp_path))
    fetch = FakeOpenMeteo()
    local.fill_from_open_meteo([place], today=TODAY, years=60, fetch=fetch, now=NOW)
    assert "start_date=1997-01-01" in fetch.urls[0]


def _ewds_files(tmp_path: Path) -> tuple[Path, Path, Path]:
    days = [date(2026, 11, 20), date(2026, 11, 21)]
    history = tmp_path / "h.nc"
    write_history(history, days, [[[1.0, 2.0], [3.0, 44.0]], [[1.0, 2.0], [3.0, 55.0]]])
    control, ensemble = tmp_path / "c.nc", tmp_path / "e.nc"
    cube = np.zeros((1, 3, 2, 2))
    cube[0, :, 1, 1] = [10.0, 60.0, 20.0]
    write_cube(control, ("forecast_period", "latitude", "longitude"), cube)
    members = np.zeros((2, 3, 2, 2))
    members[:, :, 1, 1] = [[11.0, 70.0, 21.0], [9.0, 12.0, 11.0]]
    write_cube(ensemble, ("number", "forecast_period", "latitude", "longitude"), members)
    return history, control, ensemble


def test_ewds_files_fill_the_same_store(tmp_path: Path) -> None:
    place = local.locate(*PLACE, write_thresholds(tmp_path))
    history, control, ensemble = _ewds_files(tmp_path)
    filled = local.fill_from_ewds_files(
        [place],
        history=[history],
        start=date(2026, 11, 20),
        end=date(2026, 11, 21),
        run=TODAY,
        forecast=[control, ensemble],
        now=NOW,
    )
    assert filled == {"history": 1, "forecast": 1}
    assert place.history == {date(2026, 11, 20): 44.0, date(2026, 11, 21): 55.0}
    assert place.history_source == local.EWDS_HISTORY
    assert place.runs[-1].members == ((10.0, 60.0, 20.0), (11.0, 70.0, 21.0), (9.0, 12.0, 11.0))
    assert place.runs[-1].source == local.EWDS_FORECAST
    assert local.fill_from_ewds_files([place]) == {"history": 0, "forecast": 0}
    with pytest.raises(ValueError, match="start and end"):
        local.fill_from_ewds_files([place], history=[history])
    with pytest.raises(ValueError, match="its run"):
        local.fill_from_ewds_files([place], forecast=[control])


def test_data_for_a_node_nobody_reads_touches_nothing() -> None:
    river = River(
        cell=(1.025, 1.025), size=5.0, distance_km=1.0, own_cell=(1.025, 1.025), own_size=5.0
    )
    place = Place(id="a", name="a", lon=1.0, lat=1.0, river=river)
    assert local.add_history([place], {(9.0, 9.0): {TODAY: 1.0}}, source="s") == 0
    assert local.add_runs([place], {(9.0, 9.0): (TODAY, [[1.0]])}, source="s") == 0
    assert (
        local.add_runs([place], {(0.975, 1.025): (TODAY, [[1.0, float("nan")]])}, source="s") == 1
    )
    assert place.runs[0].members == ((1.0, None),)


def test_open_meteo_urls_and_answers() -> None:
    url = openmeteo.flood_url([NODE, (8.375, 45.975)], start=date(2023, 5, 1), end=date(2023, 5, 3))
    assert url == (
        "https://flood-api.open-meteo.com/v1/flood?longitude=11.875,8.375"
        "&latitude=44.275,45.975&daily=river_discharge&models=seamless_v4"
        "&start_date=2023-05-01&end_date=2023-05-03"
    )
    cases: tuple[dict[str, Any], ...] = (
        {"nodes": []},
        {"nodes": [NODE] * 51},
        {"nodes": [NODE], "start": date(2023, 5, 1)},
        {"nodes": [NODE]},
    )
    for bad in cases:
        with pytest.raises(ValueError):
            openmeteo.flood_url(**bad)
    daily = openmeteo.parse_daily(
        answer(1, ["2023-05-16", "2023-05-17"], river_discharge=[162.68, None]), [NODE]
    )
    assert daily == {NODE: {date(2023, 5, 16): 162.68}}
    with pytest.raises(GlofasEwdsError, match="2 nodes: too many points"):
        openmeteo.parse_daily({"error": True, "reason": "too many points"}, [NODE, NODE])
    with pytest.raises(GlofasEwdsError, match="no daily"):
        openmeteo.parse_daily([{"x": 1}], [NODE])
    assert openmeteo.parse_members(answer(1, [], river_discharge=[]), [NODE]) == {}
    with pytest.raises(ValueError, match="not an Open-Meteo"):
        openmeteo.fetch("https://example.org/")


def _client(handler: Any) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_fetch_reads_json_or_says_it_did_not_come() -> None:
    url = openmeteo.FLOOD_API + "?x=1"
    ok = _client(lambda r: httpx.Response(200, json={"daily": {}}))
    assert openmeteo.fetch(url, client=ok) == {"daily": {}}

    calls: list[int] = []

    def down(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        raise httpx.ConnectTimeout("timed out", request=request)

    waits: list[float] = []
    with pytest.raises(GlofasEwdsError, match="did not answer: timed out"):
        openmeteo.fetch(url, client=_client(down), sleep=waits.append)
    assert len(calls) == 3  # the request, then two more tries
    assert waits == [3.0, 6.0]  # the shared policy: the wait doubles


def test_fetch_retries_a_busy_server_but_not_a_wrong_request() -> None:
    url = openmeteo.FLOOD_API + "?x=1"
    answers = iter([httpx.Response(503), httpx.Response(200, json={"daily": {}})])
    assert openmeteo.fetch(url, client=_client(lambda r: next(answers)), sleep=lambda s: None) == {
        "daily": {}
    }

    calls: list[int] = []

    def wrong(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(400, json={"error": True, "reason": "bad date"})

    with pytest.raises(GlofasEwdsError, match="HTTP 400, bad date"):
        openmeteo.fetch(url, client=_client(wrong))
    assert len(calls) == 1
    with pytest.raises(GlofasEwdsError, match="not JSON"):
        openmeteo.fetch(url, client=_client(lambda r: httpx.Response(200, text="<html>")))
    with pytest.raises(GlofasEwdsError, match=r"HTTP 502$"):
        openmeteo.fetch(url, retries=0, client=_client(lambda r: httpx.Response(502)))


def test_fetch_opens_and_closes_its_own_client(monkeypatch: pytest.MonkeyPatch) -> None:
    made: list[httpx.Client] = []
    real = httpx.Client

    def client(**kwargs: Any) -> httpx.Client:
        made.append(real(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=[]))))
        assert kwargs["headers"] == {"User-Agent": "glofas-ewds"}
        return made[-1]

    monkeypatch.setattr(httpx, "Client", client)
    assert openmeteo.fetch(openmeteo.FLOOD_API + "?x=1") == []
    assert made[0].is_closed


def test_open_streams_with_the_shared_retry_policy(tmp_path: Path) -> None:
    answers = iter([httpx.Response(503), httpx.Response(200, content=b"x" * 10)])
    waits: list[float] = []
    transport = httpx.MockTransport(lambda r: next(answers))
    with local._open("https://example.org/f", sleep=waits.append, transport=transport) as body:
        assert body.read(4) == b"x" * 10
        assert body.read(4) == b""
    assert waits == [1.0]

    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with (
        pytest.raises(OSError, match="refused"),
        local._open(
            "https://example.org/f", sleep=lambda s: None, transport=httpx.MockTransport(down)
        ),
    ):
        pass  # pragma: no cover
    with (
        pytest.raises(OSError, match="HTTP 404"),
        local._open(
            "https://example.org/f",
            transport=httpx.MockTransport(lambda r: httpx.Response(404)),
        ),
    ):
        pass  # pragma: no cover


def test_a_broken_body_is_an_os_error() -> None:
    def chunks() -> Any:
        yield b"x"
        raise httpx.ReadError("reset")

    body = local._Body(chunks())
    assert body.read() == b"x"
    with pytest.raises(OSError, match="reset"):
        body.read()


# --- the command line ------------------------------------------------------


@pytest.fixture
def data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    write_thresholds(tmp_path)
    monkeypatch.setattr(openmeteo, "fetch", FakeOpenMeteo())
    monkeypatch.setattr(
        local.fill_from_open_meteo,
        "__kwdefaults__",
        {
            **(local.fill_from_open_meteo.__kwdefaults__ or {}),
            "fetch": openmeteo.fetch,
            "today": TODAY,
        },
    )
    monkeypatch.setattr(cli, "_today", lambda: TODAY)
    return tmp_path


def run(*args: str) -> int:
    return cli.main(list(args))


def test_init_then_everything_reads_the_store(
    data: Path, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    listed = tmp_path / "places.csv"
    listed.write_text("name,lon,lat\n# a comment\nNowhere,2.0,2.0,3\n")
    assert (
        run(
            "init",
            "--data",
            str(data),
            "--place",
            "Faenza,11.93,44.28",
            "--places",
            str(listed),
            "--years",
            "1",
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "2 places, 1 with a river; history for 1, forecast for 1" in out
    assert "faenza: river cell 11.925, 44.275 at" in out
    assert "nowhere: no river that GloFAS models within reach" in out
    assert Store(data).ids() == ["faenza", "nowhere"]

    assert run("places", "--data", str(data)) == 0
    assert json.loads(capsys.readouterr().out)["count"] == 2

    assert run("facts", "faenza", "--data", str(data), "--about", "forecast") == 0
    forecast = json.loads(capsys.readouterr().out)
    assert (forecast["peak_m3s"], forecast["return_period_years"]) == (60.0, 2)
    assert forecast["ensemble"]["members"] == 3

    assert run("facts", "faenza", "--data", str(data)) == 0
    summary = capsys.readouterr().out
    facts, text = tmp_path / "facts.json", tmp_path / "text.md"
    facts.write_text(summary)
    text.write_text("A forecast peak of 60 m³/s, above the 2-year flow of 49.2.")
    assert run("check", str(text), str(facts)) == 0
    assert "Every number" in capsys.readouterr().out
    text.write_text("A forecast peak of 61 m³/s, 77 members.")
    assert run("check", str(text), str(facts)) == 1
    assert "61, 77" in capsys.readouterr().out

    # A second init keeps the place, an update adds what is missing.
    assert run("init", "--data", str(data), "--place", "Faenza,11.93,44.28") == 0
    assert run("update", "--data", str(data)) == 0
    assert "history for 0, forecast for 1" in capsys.readouterr().out.splitlines()[-3]


def test_find_reads_the_thresholds_and_stores_nothing(
    data: Path, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    assert run("find", "11.93", "44.28", "--data", str(data)) == 0
    found = json.loads(capsys.readouterr().out)
    assert found["river"]["two_year_flow_m3s"] == 49.2
    assert found["trust"]["level"] == "poor"
    assert Store(data).ids() == []
    assert run("find", "11.93", "44.28", "--data", str(tmp_path / "empty")) == 1
    assert "glofas-ewds thresholds" in capsys.readouterr().err


def test_what_the_command_refuses(
    data: Path, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    assert run("init", "--data", str(data)) == 1
    assert "no place given" in capsys.readouterr().err
    assert run("update", "--data", str(data)) == 1
    assert "run `glofas-ewds init` first" in capsys.readouterr().err
    assert run("facts", "roma", "--data", str(data)) == 1
    assert "no place 'roma'" in capsys.readouterr().err
    bad = tmp_path / "bad.csv"
    bad.write_text("Faenza,11.93,44.28\nRoma,here,there\n")
    assert run("init", "--data", str(data), "--places", str(bad)) == 1
    assert "not a place: Roma,here,there" in capsys.readouterr().err
    for wrong in ("Faenza", "Faenza,x,y", ",11.9,44.3", "Faenza,200,44"):
        with pytest.raises(SystemExit):
            run("init", "--place", wrong)
    capsys.readouterr()


def test_thresholds_command(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(local, "_open", lambda url: io.BytesIO(b"x"))
    assert run("thresholds", "--data", str(tmp_path)) == 0
    assert "2-year flow:" in capsys.readouterr().out
    assert len(list((tmp_path / "thresholds").glob("*.nc"))) == 3


def test_update_from_the_ewds(
    data: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    history, control, ensemble = _ewds_files(tmp_path)

    class FakeClient:
        def __init__(self, folder: Path) -> None:
            self.folder = folder
            self.asked: list[Any] = []

        async def history(self, start: date, end: date) -> list[Path]:
            assert (start, end) == (date(2025, 11, 28), date(2026, 11, 24))
            return [history]

        async def latest_forecast(self, *, today: date, latest_saved: date | None) -> Any:
            return None if latest_saved == TODAY else (TODAY, control)

        async def ensemble(self, run: date) -> Path:
            if FakeClient.fail:
                raise GlofasEwdsError("not published yet")
            return ensemble

        fail = False

    monkeypatch.setattr("glofas_ewds.client.EwdsClient", FakeClient)
    assert (
        run(
            "init",
            "--data",
            str(data),
            "--place",
            "Faenza,11.93,44.28",
            "--source",
            "ewds",
            "--years",
            "1",
        )
        == 0
    )
    assert "history for 1, forecast for 1" in capsys.readouterr().out
    place = Store(data).load("faenza")
    assert place.history_source == local.EWDS_HISTORY
    assert len(place.runs[-1].members) == 3
    # Nothing newer: an update asks only for the days after the last one, and no run.
    asked: list[tuple[date, date]] = []

    async def later(self: Any, start: date, end: date) -> list[Path]:
        asked.append((start, end))
        return []

    monkeypatch.setattr(FakeClient, "history", later)
    assert run("update", "--data", str(data), "--source", "ewds") == 0
    assert asked == [(date(2026, 11, 22), date(2026, 11, 24))]
    assert "history for 0, forecast for 0" in capsys.readouterr().out


def test_no_ensemble_is_a_warning_not_a_failure(
    data: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    _, control, _ = _ewds_files(tmp_path)

    class ControlOnly:
        def __init__(self, folder: Path) -> None: ...

        async def history(self, start: date, end: date) -> list[Path]:
            return []

        async def latest_forecast(self, **_: Any) -> Any:
            return TODAY, control

        async def ensemble(self, run: date) -> Path:
            raise GlofasEwdsError("not published yet")

    monkeypatch.setattr("glofas_ewds.client.EwdsClient", ControlOnly)
    assert (
        run("init", "--data", str(data), "--place", "Faenza,11.93,44.28", "--source", "ewds") == 0
    )
    captured = capsys.readouterr()
    assert "warning: no ensemble for 2026-11-28: not published yet" in captured.err
    assert len(Store(data).load("faenza").runs[-1].members) == 1
