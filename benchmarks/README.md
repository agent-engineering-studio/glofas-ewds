# Benchmarks

Two benchmarks, both in CI, both without network.

| | Run it | What it answers |
|---|---|---|
| The floods we know | `uv run python -m benchmarks.floods` | Does GloFAS hold 41 known Italian floods? 25 of 28 from long rain, 4 of 13 flash floods. |
| Faithfulness | `uv run python -m benchmarks.faithful score` | What does `check_text` let through? It finds 10 of 15 written faults: none of the 5 swapped numbers. |

`make benchmark` runs both with `--check`: it fails if the results moved, or
if `glofas_ewds.trust.KNOWN_FLOODS` quotes numbers the floods do not give.

- `floods.toml`: the list of floods (place, days, kind). `fetch.py` records
  `floods.json` from the ECMWF threshold files and Open-Meteo; `floods.py`
  judges; `results.json` is the accepted result.
- `faithful_set.py`: the questions and the hand answers, as templates.
  `faithful.py record` writes `faithful.json` from the places in `places/` and
  from `floods.json`; `faithful.py score` scores it.

What they do not measure: the forecasts issued at the time of each flood
(only the reanalysis), and the answers of a real language model (only
hand-written ones). Both are in the full write-up:
<https://agentengineering.it/glofas-ewds/benchmark/>.
