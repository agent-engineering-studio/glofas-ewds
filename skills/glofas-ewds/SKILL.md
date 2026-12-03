---
name: glofas-ewds
description: Read river discharge from GloFAS, the global flood model of Copernicus, in Python with the glofas-ewds library - the river cell of a place, daily discharge against the river's own history, the forecast peak and its return period against the official 2-, 5- and 20-year thresholds, ensemble members, how far the model can be trusted on a river, facts for an assistant, the Copernicus fire danger indices. Use when code or an answer needs river discharge, flood forecasts or return periods for a place, or mentions GloFAS, EWDS, Early Warning Data Store, CEMS, Open-Meteo flood API, cems-glofas or glofas-ewds.
---

# glofas-ewds

`glofas-ewds` is a typed Python library for GloFAS 4 river discharge and the
Copernicus fire danger indices, from the Early Warning Data Store (EWDS) or,
with no account, from the Open-Meteo flood API. Use it rather than raw
requests and your own rounding: picking the wrong 0.05° cell changes a river
by a factor of ten and nothing raises an error.

Full documentation: https://agentengineering.it/glofas-ewds/ ·
everything as plain text: https://agentengineering.it/glofas-ewds/llms-full.txt

## Setup

```bash
pip install glofas-ewds                    # pure functions; needs numpy and limen-common
pip install "glofas-ewds[netcdf]"          # + read EWDS files and the official thresholds
pip install "glofas-ewds[ewds,netcdf]"     # + download from the EWDS (cdsapi, an account)
```

Python 3.12 or newer. Open-Meteo and the ECMWF threshold files need no key.
The EWDS needs a free account, its key in `CDSAPI_URL` / `CDSAPI_KEY` or
`~/.cdsapirc`, and the licence of each dataset accepted once on its page
(until then every request answers 403).

## The data, in one paragraph

- GloFAS 4 gives the **mean discharge of a day**, in m³/s, on a **0.05° grid**
  (about 5 km), from a model: a reanalysis of the past and a daily forecast
  (one control run and 50 perturbed members).
- A **node** is a `(lon, lat)` point; it reads the cell `open_meteo_cell(lon, lat)`.
- The **official thresholds** (2-, 5-, 20-year flow of each cell) are three
  public NetCDF files of ECMWF, about 173 MB each: not on the EWDS.
- A **store** is a folder of places (`glofas-ewds init`), each with its river
  cell, thresholds, history and last forecast runs. `Facts` and the demo
  read the store and never the network.

## What to tell people before any number

- **GloFAS does not hold flash floods.** On 41 known Italian floods its
  reanalysis reached its own 2-year flow in 25 of 28 floods from days of wide
  rain and in 4 of 13 flash floods. Senigallia, 15 September 2022: 0.4 m³/s on
  a cell whose 2-year flood is 33.4. On a small river say so first.
- A discharge is a model's daily mean on a cell: **not a gauge reading**.
- **Nothing here is an alert.** The alert is the civil-protection bulletin.

## Recipes

```python
from glofas_ewds import Facts, Store, check_text, credibility, local, trust

folder = (
    local.data_folder()
)  # $GLOFAS_EWDS_DATA_DIR, else $DATA_ROOT/glofas-ewds, else ~/.cache/glofas-ewds
files = local.download_thresholds(folder)  # about 520 MB, once
place = local.locate("Faenza", 11.88, 44.29, files)  # its river cell and thresholds
local.fill_from_open_meteo([place], years=5)  # history and the newest forecast, no key
Store(folder).save(place)

place.river  # River(cell, size (2-year flow), distance_km, own_cell, own_size)
trust(place.river)  # Trust(level, size, reasons, seen, known)

facts = Facts(Store(folder))
facts.discharge("faenza")  # last day, share of days below, ratio to its own q90, return period
facts.forecast("faenza")  # peak, day, return period, ensemble, persistence, source, age_days
check_text("The peak is 180 m³/s.", facts.summary("faenza"))  # ['180']: not in the facts
facts.check_text("faenza", "The peak is 180 m³/s.")  # the same, with "faithful": False
```

**Building an assistant on it.** The package serves no protocol. Expose each
method of `Facts` (`places`, `river`, `discharge`, `forecast`, `summary`,
`check_text`) as one tool, and give the model `ANSWER_RULES` (from
`glofas_ewds`) as its instructions: the rules for wording an answer from
these facts.

The same from the shell:

```bash
glofas-ewds init --place "Faenza,11.88,44.29"   # once
glofas-ewds update                              # daily: the newest forecast
glofas-ewds facts faenza --about forecast
glofas-ewds find 11.88 44.29                    # the river cell of a point, storing nothing
```

From EWDS files instead (the source of record):

```python
from datetime import date
from glofas_ewds import EwdsClient, discharge_series, ensemble_members, references

ewds = EwdsClient("data/ewds")
history = await ewds.history(date(2024, 11, 1), date(2026, 10, 31))  # monthly files
series = discharge_series(history, nodes, start=date(2024, 11, 1), end=date(2026, 10, 31))
ref = references(series, p=0.9)  # None below a year of days
run, control = await ewds.latest_forecast()  # today's run, or yesterday's
members = ensemble_members(await ewds.ensemble(run), nodes)  # {node: (member, lead time)}
```

## Rules

1. **Never round a point to a cell yourself.** `open_meteo_cell(lon, lat)` is
   the cell both the EWDS readers and Open-Meteo give for a point (Open-Meteo's
   values belong to the cell one step east of the one it declares).
   `point_for_cell(cell)` is the way back.
2. **The river of a town is not the cell under the town.** Find it with
   `local.locate` or `nearest_river`; read `River.distance_km` and `own_size`.
   It picks the largest river within 10 km: pass `radius_km` when a bigger
   river flows nearby.
3. **Never read a discharge alone.** Compare it with the river's own history
   (`references`, `discharge_ratio`) or its own thresholds (`flood_label`).
   Never interpolate between cells.
4. **`None` is "not known"**, never "low" and never "no flood". In the facts,
   a `return_period_years` of `None` is "below the 2-year flow" only when
   `below_two_year_flow` is true.
5. **Say the source and the age.** Every fact has `source`, `fetched` and
   `age_days`. A forecast is a forecast: quote its run.
6. **`credibility` is facts, not a verdict.** Members over the 2-year flow and
   runs in a row; `runs_in_a_row` is `None` when no earlier run is stored.
   Do not turn the share into a probability of flooding.
7. **Quote `trust` with its record**, and say the record is of the reanalysis,
   not of the forecasts of the time.
8. **GloFAS 4, not 5** (`version_4_0` is pinned): version 5 gives about half.
9. **Two sources, not interchangeable for the past.** Open-Meteo's reanalysis
   starts on 1 January 1997, and after 2024 its history is its archive of
   forecasts; the EWDS reanalysis starts in 1979. Open-Meteo counts a call
   per two weeks per point, 10,000 a day.
10. **Run `check_text` on any text with numbers** written from the facts. It
    refuses a number that is not a fact; it cannot see a real number said of
    the wrong thing, so read the sentence too.
11. The fire danger indices (`fire_request`, `download_fire`, `fire_values`)
    are here, not in a wildfire library: this package is organised by source.
