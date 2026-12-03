# The benchmark: 41 floods we know

Does GloFAS hold the floods we remember? This page is the answer, with every
flood listed. It is what [`trust`](api/trust.md) quotes, and CI fails if the
library and this table disagree.

## The question

For each flood: on the river cell nearest the place
([`nearest_river`](api/rivers.md)), did the GloFAS 4 discharge reach the
**official 2-year flow of that cell** on one of the days of the flood? If it
did, the flood is *seen*: an alert built on the model's own thresholds had
something to fire on. If it did not, no threshold, ratio or percentile can
find it, because it is not in the data.

## What it measures, and what it does not

- The discharge is the **reanalysis**: the model run on the weather as it was
  later known. It is the most the model can hold of an event, so a flood
  missing here is missing for good.
- It is **not a test of the forecasts** issued in those days. That needs the
  archive of past forecasts (`cems-glofas-reforecast`, an EWDS account and
  hours of queue): that is the second benchmark, below. A flood seen here may
  still have been forecast late, or not at all.
- The floods are 41, all Italian, since 1997 (Open-Meteo's reanalysis starts
  there), and only three are in the south. Read the counts, not percentages.
- "Long" and "flash" are our labels, from the chronicle of each event: days of
  wide rain, or a storm of a few hours.
- The 2-year flow is the model's own threshold. On a river held back by dams
  (the Tiber, the Adige) the model does not know about the dams.

## The result

| Flood | Kind | River size | 2-year flow | Peak in the model | Peak / 2-year | Seen |
|---|---|---|---:|---:|---:|---|
| Po at Pontelagoscuro | long | large | 5211.4 | 10326.6 on 2000-10-17 | 1.98 | yes |
| Po at Pontelagoscuro | long | large | 5211.4 | 7924.0 on 2009-04-30 | 1.52 | yes |
| Po at Pontelagoscuro | long | large | 5211.4 | 8259.4 on 2014-11-18 | 1.58 | yes |
| Po at Pontelagoscuro | long | large | 5211.4 | 9140.1 on 2019-11-26 | 1.75 | yes |
| Dora Baltea at Ivrea | long | large | 440.8 | 828.9 on 2000-10-15 | 1.88 | yes |
| Tanaro at Alessandria | long | large | 422.1 | 1136.6 on 2016-11-25 | 2.69 | yes |
| Tevere at Roma | long | large | 2612.2 | 2248.1 on 2008-12-12 | 0.86 | no |
| Tevere at Roma | long | large | 2612.2 | 2896.3 on 2012-11-12 | 1.11 | yes |
| Arno at Pisa | long | large | 663.1 | 1015.2 on 2014-01-31 | 1.53 | yes |
| Arno at Pisa | long | large | 663.1 | 1060.7 on 2019-11-17 | 1.60 | yes |
| Ombrone at Istia d'Ombrone | long | large | 494.3 | 1195.7 on 2012-11-12 | 2.42 | yes |
| Serchio at Vecchiano | long | medium | 240.1 | 413.0 on 2009-12-24 | 1.72 | yes |
| Adige at Trento | long | large | 417.4 | 355.4 on 2018-10-30 | 0.85 | no |
| Piave at Ponte di Piave | long | large | 334.8 | 448.8 on 2018-10-30 | 1.34 | yes |
| Brenta at Bassano del Grappa | long | large | 314.0 | 740.3 on 2018-10-29 | 2.36 | yes |
| Tagliamento at Latisana | long | large | 736.2 | 1573.0 on 2018-10-29 | 2.14 | yes |
| Bacchiglione at Vicenza | long | medium | 111.3 | 170.8 on 2010-11-01 | 1.53 | yes |
| Toce at Candoglia | long | large | 404.5 | 556.2 on 2020-10-03 | 1.38 | yes |
| Sesia at Vercelli | long | large | 511.6 | 750.6 on 2020-10-03 | 1.47 | yes |
| Secchia at Bastiglia | long | medium | 153.0 | 197.2 on 2014-01-18 | 1.29 | yes |
| Panaro at Nonantola | long | medium | 117.0 | 112.5 on 2020-12-06 | 0.96 | no |
| Reno at Casalecchio di Reno | long | small | 97.2 | 107.9 on 2019-02-02 | 1.11 | yes |
| Pescara at Pescara | long | medium | 178.5 | 278.9 on 2013-12-02 | 1.56 | yes |
| Bradano at Metaponto | long | large | 322.5 | 603.0 on 2011-03-02 | 1.87 | yes |
| Lamone at Faenza | long | small | 49.2 | 102.3 on 2023-05-02 | 2.08 | yes |
| Lamone at Faenza | long | small | 49.2 | 162.7 on 2023-05-16 | 3.31 | yes |
| Lamone at Faenza | long | small | 49.2 | 63.3 on 2024-09-19 | 1.29 | yes |
| Savio at Cesena | long | small | 56.2 | 165.0 on 2023-05-17 | 2.93 | yes |
| Calore at Benevento | flash | large | 479.7 | 248.5 on 2015-10-15 | 0.52 | no |
| Idice at Budrio | flash | small | 43.2 | 68.0 on 2024-10-19 | 1.57 | yes |
| Misa at Senigallia | flash | small | 33.4 | 41.2 on 2014-05-03 | 1.23 | yes |
| Misa at Senigallia | flash | small | 33.4 | 0.4 on 2022-09-17 | 0.01 | no |
| Magra at Aulla | flash | medium | 113.3 | 29.1 on 2011-10-25 | 0.26 | no |
| Entella at Chiavari | flash | small | 41.7 | 47.5 on 2014-11-11 | 1.14 | yes |
| Bisagno at Genova | flash | small | 13.4 | 10.3 on 2011-11-05 | 0.77 | no |
| Bisagno at Genova | flash | small | 13.4 | 8.1 on 2014-10-10 | 0.61 | no |
| Baganza at Parma | flash | small | 69.9 | 24.5 on 2014-10-14 | 0.35 | no |
| Bisenzio at Campi Bisenzio | flash | small | 32.4 | 34.4 on 2023-11-02 | 1.06 | yes |
| Seveso at Milano Niguarda | flash | small | 75.9 | 42.5 on 2014-07-08 | 0.56 | no |
| Cedrino at Galtellì | flash | small | 91.3 | 70.6 on 2013-11-18 | 0.77 | no |
| Rio Ardenza at Livorno | flash | small | 4.5 | 3.7 on 2017-09-10 | 0.81 | no |

| River size | Long rain: seen of known | Flash floods: seen of known |
|---|---|---|
| large | 16 of 18 | 0 of 1 |
| medium | 4 of 5 | 0 of 1 |
| small | 5 of 5 | 4 of 11 |
| none | - | - |
| all | 25 of 28 | 4 of 13 |

The headline: **25 of 28 floods from long rain, 4 of 13 flash floods.** The
lowest of all is the Misa at Senigallia on 15 September 2022: 0.4 m³/s on a
cell whose 2-year flood is 33.4 m³/s. The same cell holds the flood of 3 May
2014 (41.2 m³/s, 1.23 times the level): the river is in the model, that storm
was not.

## Run it

```bash
uv run python -m benchmarks.floods            # this table: no key, no network
uv run python -m benchmarks.floods --check    # what CI runs
uv run python -m benchmarks.fetch             # record the data again (network, 520 MB of thresholds)
```

The data are in `benchmarks/floods.json`: for every flood the river cell, its
three official thresholds and the daily discharge from ten days before to ten
days after. The list is `benchmarks/floods.toml`; add a flood there, run
`fetch`, then `floods --write`, and update `KNOWN_FLOODS` in
`glofas_ewds.trust`: `--check` will tell you the numbers to write.

## The faithfulness set

A second benchmark is about words, not rivers: how faithfully a text quotes
the facts. Five questions with real facts, two hand-written answers each (one
faithful, one with faults written on purpose), every number labelled with the
fact it is said of.

```bash
uv run python -m benchmarks.faithful score
```

Of the 15 faults, [`check_text`](api/text.md) finds the 10 numbers that are
invented or wrongly rounded, and none of the 5 that are swapped: a real figure
of the facts said of the wrong thing. No model wrote these answers; asking a
model, and a second one to label what it wrote, is the next step.

Discharge: GloFAS, Copernicus Emergency Management Service, served by
Open-Meteo. Thresholds: GloFAS v4 flood thresholds, ECMWF.

## The forecast, by lead time

The floods above test the **reanalysis**. `benchmarks/skill.py` tests the
**forecast**: on the 32 river cells of those floods, every GloFAS 4
reforecast of 2003-2023 (twice a week, 11 members) gives, for each day ahead
from 1 to 7, the share of members at or above the official 2-year flow of the
cell. That probability is scored against the reanalysis of the same day
(`glofas_ewds.skill`), by lead time and by the size of the river (the classes
of `trust`):

- **hit rate**: of the days the river reached its 2-year flow, the share
  warned with a probability of at least 0.5;
- **false alarm ratio**: of the days warned, the share it did not;
- **Brier score** and **Brier skill score** against the base rate;
- the **reliability diagram**: how often a forecast of 0.3 comes true.

For the known floods of those years it also gives the highest probability any
run reached on the days of the flood, at each lead time.

"Happened" is the reanalysis: the model's own river, so this measures how well
the forecast foresees the model. A flash flood the reanalysis misses is no
event here (the table above is where those show).

```sh
uv run python -m benchmarks.skill fetch --year 2014   # an EWDS key; hours of queue
uv run python -m benchmarks.skill score --write       # no network: skill.json
```

The whole period is about 500 EWDS requests: the `skill` workflow
(`.github/workflows/skill.yml`, on demand) spreads them over one job per half
year and opens a pull request with `benchmarks/skill.json`. **Not measured
yet**: the table appears here when that run is merged.
