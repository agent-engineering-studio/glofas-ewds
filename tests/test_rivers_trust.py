from __future__ import annotations

from pathlib import Path

import netCDF4
import numpy as np
import pytest
from limen_common import Level, Point, Reliability, haversine_m

from glofas_ewds import (
    KNOWN_FLOODS,
    River,
    distance_km,
    nearest_river,
    open_meteo_cell,
    point_for_cell,
    threshold_window,
    trust,
)
from glofas_ewds.trust import FAR_KM, MEASURED_ON, REASONS, size_class

#: The Lamone at Faenza, as the official 2-year file holds it (m³/s).
FAENZA = (11.88, 44.29)
LAMONE = {(11.875, 44.275): 49.2, (11.925, 44.275): 50.4, (11.925, 44.325): 3.0}


def test_distance_is_in_kilometres() -> None:
    assert distance_km((11.0, 44.0), (11.0, 45.0)) == pytest.approx(111.19, abs=0.05)
    assert distance_km(FAENZA, FAENZA) == 0.0
    # The deprecated name is limen_common.haversine_m, in km.
    far = ((11.0, 44.0), (16.8, 40.4))
    assert distance_km(*far) == haversine_m(Point(*far[0]), Point(*far[1])) / 1000


def test_cells_are_limen_common_points_equal_to_plain_tuples() -> None:
    cell = open_meteo_cell(*FAENZA)
    assert isinstance(cell, Point)
    assert isinstance(point_for_cell(cell), Point)
    assert cell == (cell.lon, cell.lat)
    assert {(cell.lon, cell.lat): 1}[cell] == 1


def test_point_for_cell_is_the_way_back() -> None:
    for cell in [(11.875, 44.275), (8.425, 45.975), (16.825, 40.425), (-0.025, 51.475)]:
        assert open_meteo_cell(*point_for_cell(cell)) == cell


def test_the_river_is_the_nearest_cell_of_the_largest_channel() -> None:
    river = nearest_river(LAMONE, *FAENZA)
    assert river is not None
    assert river.cell == (11.875, 44.275)
    assert river.size == 49.2
    assert river.distance_km == pytest.approx(1.7, abs=0.05)
    assert river.own_cell == open_meteo_cell(*FAENZA) == (11.925, 44.275)
    assert river.own_size == 50.4
    assert river.moved


def test_a_slope_beside_the_channel_is_not_the_river() -> None:
    # The cell under the place carries 16, the channel 147: the Toce at Candoglia.
    sizes = {(8.475, 45.975): 16.0, (8.425, 45.975): 147.0}
    river = nearest_river(sizes, 8.43, 45.97)
    assert river is not None
    assert river.cell == (8.425, 45.975)
    assert river.own_size == 16.0


def test_a_larger_river_nearby_wins_unless_the_radius_says_no() -> None:
    # Campi Bisenzio: the Bisenzio under the town, the Arno 5 km south.
    sizes = {(11.125, 43.825): 32.4, (11.125, 43.775): 349.9}
    assert nearest_river(sizes, 11.13, 43.82).cell == (11.125, 43.775)  # type: ignore[union-attr]
    assert nearest_river(sizes, 11.13, 43.82, radius_km=3).cell == (11.125, 43.825)  # type: ignore[union-attr]


def test_no_river_is_none_not_a_small_river() -> None:
    assert nearest_river({}, *FAENZA) is None
    assert nearest_river({(11.875, 44.275): 0.0}, *FAENZA) is None
    assert nearest_river({(13.0, 46.0): 500.0}, *FAENZA) is None
    lonely = nearest_river({(11.875, 44.275): 49.2}, *FAENZA)
    assert lonely is not None
    assert lonely.own_size is None


def test_size_classes() -> None:
    assert [size_class(v) for v in (None, 0.0, 49.2, 99.9, 100.0, 299.9, 300.0, 5211.4)] == [
        "none",
        "none",
        "small",
        "small",
        "medium",
        "medium",
        "large",
        "large",
    ]


def _river(size: float, km: float = 1.0, *, moved: bool = False) -> River:
    cell = (11.875, 44.275)
    return River(
        cell=cell,
        size=size,
        distance_km=km,
        own_cell=(11.925, 44.275) if moved else cell,
        own_size=None,
    )


def test_trust_is_the_size_of_the_river_with_its_record() -> None:
    large = trust(_river(5211.4))
    assert (large.level, large.size, large.reasons) == ("good", "large", ())
    assert (large.seen, large.known) == (16, 19)
    medium = trust(_river(153.0))
    assert (medium.level, medium.reasons, medium.seen, medium.known) == (
        "fair",
        ("medium_river",),
        4,
        6,
    )
    small = trust(_river(49.2, moved=True))
    assert (small.level, small.reasons) == ("poor", ("small_river", "other_cell"))
    assert (small.seen, small.known) == (9, 16)


def test_a_far_river_is_never_good() -> None:
    far = trust(_river(5211.4, FAR_KM + 0.1))
    assert (far.level, far.reasons) == ("fair", ("river_far",))
    assert trust(_river(49.2, 9.0)).level == "poor"


def test_no_river_is_no_trust() -> None:
    none = trust(None)
    assert (none.level, none.size, none.reasons, none.known) == ("none", "none", ("no_river",), 0)


def test_every_reason_has_words_and_the_record_says_what_it_is() -> None:
    for river in (None, _river(49.2, 9.0, moved=True), _river(153.0), _river(900.0)):
        assert all(r in REASONS for r in trust(river).reasons)
    assert "reanalysis" in MEASURED_ON
    assert "not the forecasts" in MEASURED_ON
    assert sum(k for kinds in KNOWN_FLOODS.values() for _, k in kinds.values()) == 41


def _write(path: Path) -> None:
    lats = [44.375, 44.325, 44.275, 44.225]
    lons = [11.825, 11.875, 11.925, 11.975]
    grid = np.array(
        [
            [1.0, 2.0, 3.0, 4.0],
            [5.0, np.nan, 3.0, 0.0],
            [9.0, 49.2, 50.4, -1.0],
            [7.0, 8.0, 6.0, 5.0],
        ]
    )
    with netCDF4.Dataset(path, "w") as ds:
        ds.createDimension("lat", 4)
        ds.createDimension("lon", 4)
        ds.createVariable("lat", "f8", ("lat",))[:] = lats
        ds.createVariable("lon", "f8", ("lon",))[:] = lons
        v = ds.createVariable("rl", "f4", ("lat", "lon"), fill_value=-9999.0)
        v[:] = np.ma.masked_invalid(grid)


def test_threshold_window_is_the_positive_cells_within_the_radius(tmp_path: Path) -> None:
    path = tmp_path / "rl2.nc"
    _write(path)
    near = threshold_window(path, *FAENZA, radius_km=4.0)
    assert near == {
        (11.875, 44.275): pytest.approx(49.2),
        (11.925, 44.275): pytest.approx(50.4),
    }
    wide = threshold_window(path, *FAENZA, radius_km=30.0)
    assert len(wide) == 13  # 16 cells less the masked one, the zero and the negative
    assert threshold_window(path, 2.0, 2.0, radius_km=10.0) == {}
    river = nearest_river(wide, *FAENZA)
    assert river is not None
    assert river.cell == (11.875, 44.275)


def test_trust_on_the_shared_scale_keeps_its_word() -> None:
    for river in (_river(5211.4), _river(153.0), _river(49.2), _river(5211.4, FAR_KM + 1)):
        found = trust(river)
        common = found.common()
        assert isinstance(found.level, Level)
        assert common.measured and common.level == found.level
        assert common.reasons[-1].startswith(
            f"GloFAS reached the 2-year flow in {found.seen} of {found.known} known floods"
        )
    assert trust(_river(153.0)).common().reasons[0] == REASONS["medium_river"]
    nothing = trust(None).common()
    assert nothing == Reliability.not_measured(REASONS["no_river"])
    assert nothing.level == Level.NONE
