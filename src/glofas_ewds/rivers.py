"""The river nearest a place, on a grid where a cell is not a river.

Pure: nothing here does I/O.

A town is a point; its river is somewhere in the 0.05° cells around it, and
the cell under the town hall is usually not it. On the Toce near Candoglia the
cell under the point carries 16 m³/s and the next one 147. :func:`nearest_river`
takes the size of every cell around a place (the 2-year flow of the official
thresholds, :func:`~glofas_ewds.thresholds.threshold_window`, or your own
reference per cell) and says which cell holds the river, how far it is and how
it compares with the cell of the place itself.

It finds the **largest** river within the radius, at its nearest cell. A town
on a tributary five kilometres from the Po gets the Po: read ``distance_km``
and ``own_size`` before you trust the choice, and pass a smaller radius when
you know better.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from glofas_ewds.cells import Node, distance_km, open_meteo_cell

#: How far from a place its river is looked for, in kilometres.
RIVER_RADIUS_KM: Final = 10.0
#: A cell is "the river" when it carries at least this share of the largest
#: cell in the radius: the channel, not the slope beside it.
RIVER_SHARE: Final = 0.5


@dataclass(frozen=True, slots=True)
class River:
    """The cell that holds the river of a place."""

    #: The centre of the river's cell, as the EWDS labels it.
    cell: Node
    #: The size of that cell, in the unit you gave (m³/s).
    size: float
    #: From the place to the centre of the cell.
    distance_km: float
    #: The cell the place itself reads (:func:`~glofas_ewds.cells.open_meteo_cell`).
    own_cell: Node
    #: The size of the place's own cell; ``None`` when it has none (no river network).
    own_size: float | None

    @property
    def moved(self) -> bool:
        """Is the river in another cell than the one the place reads?"""
        return self.cell != self.own_cell


def nearest_river(
    sizes: Mapping[Node, float],
    longitude: float,
    latitude: float,
    *,
    radius_km: float = RIVER_RADIUS_KM,
    share: float = RIVER_SHARE,
) -> River | None:
    """The nearest cell of the largest river within ``radius_km`` of a place.

    ``sizes`` is ``{cell centre: m³/s}`` for the cells around the place.
    ``None`` when no cell in the radius has a positive size: there is no river
    here that GloFAS models, which is not "the river is low".
    """
    here = (longitude, latitude)
    near = {
        cell: (size, distance_km(here, cell))
        for cell, size in sizes.items()
        if size > 0 and distance_km(here, cell) <= radius_km
    }
    if not near:
        return None
    largest = max(size for size, _ in near.values())
    channel = {c: v for c, v in near.items() if v[0] >= share * largest}
    cell = min(channel, key=lambda c: (channel[c][1], -channel[c][0]))
    own = open_meteo_cell(longitude, latitude)
    own_size = sizes.get(own)
    return River(
        cell=cell,
        size=channel[cell][0],
        distance_km=channel[cell][1],
        own_cell=own,
        own_size=own_size if own_size is not None and own_size > 0 else None,
    )


__all__ = ["RIVER_RADIUS_KM", "RIVER_SHARE", "River", "nearest_river"]
