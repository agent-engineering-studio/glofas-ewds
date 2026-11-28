# Notebooks

Four notebooks that tell what `glofas-ewds` does, from the river of a town to
the facts an assistant may quote. Each one is saved **with its results**: read
it here like an article, or run it.

| | Notebook | What it shows | Data | Run it |
|---|---|---|---|---|
| 1 | [The river of a town](01_the_river_of_a_town.ipynb) | The Lamone at Faenza: its river cell, five years of history, the forecast with its 51 members. | live: Open-Meteo, no key | [Colab](https://colab.research.google.com/github/agent-engineering-studio/glofas-ewds/blob/main/notebooks/01_the_river_of_a_town.ipynb) |
| 2 | [The floods we know](02_the_floods_we_know.ipynb) | 41 Italian floods: the ones the model holds, and the flash floods it does not. | offline: `benchmarks/floods.json` | [Colab](https://colab.research.google.com/github/agent-engineering-studio/glofas-ewds/blob/main/notebooks/02_the_floods_we_know.ipynb) |
| 3 | [What stands behind a forecast peak](03_behind_a_forecast.ipynb) | Members and runs behind a peak, as facts; "not known" is not zero. | live for today; a replay for May 2023 | [Colab](https://colab.research.google.com/github/agent-engineering-studio/glofas-ewds/blob/main/notebooks/03_behind_a_forecast.ipynb) |
| 4 | [Facts, not guesses](04_facts_not_guesses.ipynb) | The facts, `check_text`, and what the check cannot see. | offline: `benchmarks/faithful.json` | [Colab](https://colab.research.google.com/github/agent-engineering-studio/glofas-ewds/blob/main/notebooks/04_facts_not_guesses.ipynb) |

## Run them on your computer

```bash
git clone https://github.com/agent-engineering-studio/glofas-ewds
cd glofas-ewds
uv sync --group examples
uv run --group examples jupyter lab notebooks    # or open them in VS Code
```

With Docker: `docker compose --profile notebooks up notebooks`, then
<http://localhost:8886>. To run all of them again and save the new results:
`make notebooks`.

## Good to know

- Notebooks 1 and 3 ask the public Open-Meteo flood API: no account, no key,
  about 130 of its 10,000 daily calls for five years of one place. Their
  numbers are those of the day they were last run.
- The replay in notebook 3 is an illustration built from the reanalysis: it
  is **not** what GloFAS forecast in May 2023, and the notebook says so.
- Discharge: GloFAS, Copernicus Emergency Management Service, served by
  Open-Meteo ([CC BY 4.0](https://open-meteo.com/en/license)). Thresholds:
  GloFAS v4 flood thresholds, ECMWF. If you share a figure, credit them:
  *"Contains modified Copernicus Emergency Management Service information"*.
- A model's discharge is not a gauge reading and not an alert. For official
  warnings, see the bulletin of the civil protection.
