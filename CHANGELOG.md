# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.6.0] - 2026-12-03

> The library joins the shared Limen building blocks (limen-common: one retry
> policy, one data folder, one point, one reliability scale) and gains the
> tools to measure what a forecast is worth by lead time, from the GloFAS
> reforecasts. The table itself is not measured yet: it comes from the
> `skill` workflow, which needs the EWDS key and hours of queue.

### Changed

- The library now depends on [limen-common](https://github.com/agent-engineering-studio/limen-common)
  (`limen-common[http]>=0.1.1`), the building blocks shared by the Limen
  libraries. `import glofas_ewds` still loads only numpy and limen-common:
  `httpx` is imported when a request is sent. ([#15])
- `openmeteo.fetch` asks through `limen_common.http.send_sync`. Retried: a
  dropped connection, a timeout, 429, 500, 502, 503, 504; the wait doubles
  from `pause` (3 s, then 6 s; before, 3 s each time), a `Retry-After` is
  honoured, no wait is longer than 30 s. **No longer retried**: any other
  error status (a 400 now raises at once, with Open-Meteo's `reason`) and an
  answer that is not JSON. New keyword arguments `client` (an `httpx.Client`
  of yours) and `sleep`.
- The threshold files are downloaded with `httpx` and the same retry policy
  (before: `urllib`, no retry); a download that fails still leaves no file.
- `local.data_folder()` follows `limen_common.data_dir`:
  `GLOFAS_EWDS_DATA_DIR` (new, `local.DATA_DIR`) moves this library's folder
  alone, before `$DATA_ROOT/glofas-ewds`. Without either it is still
  `~/.cache/glofas-ewds`, so a folder already filled keeps being read.
- `declared_cell`, `open_meteo_cell` and `point_for_cell` return a
  `limen_common.Point` (lon, lat): equal to the plain tuple and hashed the
  same, so stores and dictionaries keyed by tuples read it unchanged. `Node`
  stays the type of any (lon, lat) pair.
- Distances are `limen_common.haversine_m`: mean Earth radius 6,371.0088 km
  instead of 6,371 km (0.14 m more in 100 km).
- `Trust.level` is a `limen_common.Level` (a `str` equal to `good`, `fair`,
  `poor`, `none`, as before).

### Added

- **The skill of the forecast, by lead time** ([#14]): `glofas_ewds.skill`
  scores exceedance probabilities against what happened: `pairs(members, run,
  history, threshold)` gives `(lead, probability, happened)` for one forecast,
  `score` and `by_lead` give hit rate, false alarm ratio, Brier score, Brier
  skill score and the reliability diagram (`Skill`, `Band`). A measure with
  nothing to measure is `None`.
- The GloFAS 4 reforecasts from the EWDS: `reforecast_request`,
  `download_reforecast` (a month of runs, control or 10 perturbed members),
  `reforecast_members` (a file of several runs, `{node: {run: (member,
  lead)}}`), `REFORECAST_DATASET`, `REFORECAST_YEARS` (2003-2023, from the EWDS
  constraints on 3 December 2026). A live contract test checks the request
  and the file.
- `benchmarks/skill.py` and the `skill` workflow (on demand): every
  reforecast of 2003-2023 on the 32 river cells of the known floods, scored
  against the reanalysis at the 2-year flow, by lead time 1-7 days and river
  size, plus the best probability on the days of each known flood. The table
  is `benchmarks/skill.json`, written by the workflow's pull request: **not
  measured yet**.
- `Trust.common()`: the trust of a node as a `limen_common.Reliability`. Not
  measured where GloFAS models no river; otherwise the score where the shared
  scale starts the same word (0.7, 0.4, 0.0), so the level is unchanged, with
  the reasons and the record of known floods as sentences.

### Deprecated

- `distance_km` (use `limen_common.haversine_m`, in metres). It goes in 0.7.

[#14]: https://github.com/agent-engineering-studio/glofas-ewds/issues/14
[#15]: https://github.com/agent-engineering-studio/glofas-ewds/issues/15

## [0.5.0] - 2026-11-29

> The library handles data only: it no longer serves a protocol. An
> assistant, or a tool server, built on it calls the functions below, one
> tool per method of `Facts`.

### Removed

- The MCP server (`glofas_ewds.mcp_server`, `glofas-ewds mcp`, the `mcp`
  extra, the `mcp` service of `compose.yaml`). Breaking: the extra and the
  subcommand are gone.

### Added

- `Facts.check_text(place_id, text)`: the numbers of a text that are in none
  of the facts of a place, as `{"place", "not_in_the_facts", "faithful"}`
  (what the `check_text` tool of the server did).
- `ANSWER_RULES` (`facts`, exported from the package): the rules for whoever
  words an answer from `Facts`, meant as the instructions of an assistant or
  a tool server built on this package (the instructions of the server).

## [0.4.0] - 2026-11-28

> The library brought to the standard of its sisters: a command line, Docker,
> a page for a municipality, facts for assistants, a trust level per river and
> a benchmark of known floods. Nothing that existed changed;
> `import glofas_ewds` still needs only numpy.
>
> The headline is a limit, measured: **GloFAS does not hold flash floods.** On
> 41 known Italian floods since 1997 its reanalysis reached its own 2-year
> flow in 25 of 28 floods from days of rain and in 4 of 13 flash floods
> (Senigallia, 15 September 2022: 0.4 m³/s on a cell whose 2-year flood is
> 33.4 m³/s).

### Added

- `nearest_river` and `River` (`rivers`): the cell that holds the river of a
  place, on the size of every cell around it; `threshold_window` reads those
  sizes from the official 2-year file. `point_for_cell` and `distance_km`
  (`cells`).
- `trust`, `Trust`, `size_class`, `KNOWN_FLOODS` (`trust`): how far to trust a
  node, by the size of its river, with the record of known floods behind each
  level. `benchmarks/floods.py` holds the 41 floods and fails in CI if the
  library quotes numbers the data do not give.
- `credibility` and `Credibility` (`credibility`): the members that reach the
  2-year flow and the runs in a row that forecast it. Facts, not a verdict;
  with no earlier run, persistence is `None`.
- `Store`, `Place`, `Run` (`store`): places on disk, one JSON file each, with
  the source and the time of every download. `local`: `data_folder`,
  `download_thresholds`, `locate`, `fill_from_open_meteo`,
  `fill_from_ewds_files`.
- `Facts` (`facts`): `places`, `river`, `discharge`, `forecast`, `summary` as
  plain dictionaries, each with its source and its age; read from the store,
  never from the network.
- `check_text` (`text`): the numbers of a text that are in none of the facts.
  `benchmarks/faithful.py` measures what it lets through: 10 of 15 written
  faults found, none of the 5 swapped numbers.
- An MCP server (`glofas-ewds mcp`, extra `mcp`), on standard input or over
  HTTP on port 8773.
- The `glofas-ewds` command: `init`, `update`, `places`, `facts`, `find`,
  `check`, `thresholds`, `mcp`.
- `openmeteo`: `flood_url`, `parse_daily`, `parse_members`, `fetch`. The same
  GloFAS 4 numbers from the public Open-Meteo flood API, with the standard
  library alone: the default source of `init`, so the first run needs no
  account. Open-Meteo is a third party with its own terms; the EWDS stays the
  source of record (`--source ewds`).
- A page for a municipality (`demo/`): Next.js and Bootstrap Italia, in
  Italian and in English, on data already downloaded, with their age first.
- Docker: `Dockerfile`, `compose.yaml` (the demo on 3008, the MCP server on
  8773, Jupyter on 8886, fixed container names), `.env.example`.
- A complete `Makefile` with `make help`; `make init`, `data`, `demo`,
  `docker`, `down`, `notebooks`, `benchmark`.
- Four notebooks, saved with their results.
- `llms.txt`, `llms-full.txt` and an agent skill, built with the site;
  `publiccode.yml`; `SECURITY.md`; pages for Limen and, in Italian, for a
  public body.
- README traps 12 and 13: Open-Meteo's reanalysis starts in 1997; the river of
  a town is not the largest cell nearby.
- A test that no module imports Limen or a sister library.

### Changed

- `make check` also runs the two benchmarks. CI builds the Docker images,
  starts the demo and validates `publiccode.yml`.

## [0.3.0] - 2026-11-28

> The processing logic that lived in Limen, moved here. Every function below
> gives Limen's numbers on fixed inputs (`tests/test_limen_parity.py`).
> Nothing that existed changed; `import glofas_ewds` still needs only numpy.

### Added

- `flood_label` and `FloodLabel` (`return_period`): a forecast peak as a
  return-period label, "above the 5-year flood". The peak is recovered as
  ratio times reference and compared with the thresholds of the same cell;
  without a reference or the 2-year threshold there is no label. The day of
  a saved run's peak is kept only within `PEAK_TOLERANCE` of the recovered
  peak.
- `glofas_ewds.thresholds`: the official GloFAS v4 thresholds, which the EWDS
  does not serve and ECMWF publishes as three public NetCDF files.
  `threshold_file_name` and `threshold_url` say where they are;
  `read_threshold` and `flood_thresholds` (extra `netcdf`) read them in the
  cell `open_meteo_cell` chooses, only over the rectangle of your nodes.
  The download is yours.
- `peak_day` (`ensemble`) and `forecast_peak_days` (`glofas`): the day a
  forecast peaks. Lead time k is the day `run + k`.
- `reference_before` and `peak_ratios` (`reference`), for a replay: a node's
  reference from the days before a window only, and for each day the peak of
  the next `PEAK_WINDOW_DAYS` over that reference.

### Changed

- The documentation site is built with [Zensical](https://zensical.org)
  (`zensical.toml`) instead of MkDocs; `mkdocs.yml` and `mkdocs-material` are
  gone. Same pages, same URLs.

## [0.2.0] - 2026-11-05

> Released before the first live run. On 2026-11-05 `live.yml` passed against
> the real EWDS, including the ensemble file. The control run is unchanged
> from 0.1.

### Added

- Live contract tests (`tests/test_live.py`, marker `live`, `GLOFAS_EWDS_LIVE=1`
  and an EWDS key): the cell one step east, the same numbers as Open-Meteo's
  `consolidated_v4`, the history latency and the intermediate fallback, the
  shape of the forecast file, the FWI names. Weekly in CI (`live.yml`); a
  failure opens an issue, and with an `ANTHROPIC_API_KEY` secret Claude adds
  a diagnosis from the log.
- README trap 11: Open-Meteo's history after 2024 is its forecast archive,
  not the reanalysis.
- The ensemble: `forecast_request(product=ENSEMBLE)`, `download_ensemble`,
  `EwdsClient.ensemble`, `ensemble_members` (member, lead time) per node, and
  the pure `exceedance_probability` / `exceedance_by_lead`.
- Return levels from a node's own reanalysis: `discharge_by_day`,
  `annual_maxima`, `gumbel_fit` (L-moments), `return_level`, `return_levels`.
  Not the official GloFAS thresholds, which the EWDS does not serve.

### Changed

- Forecast files are read by the names of their dimensions (member, lead
  time, run, latitude, longitude), so the control run and the ensemble share
  one reader; a 4-D file with unknown names is read as before, by position,
  and anything else raises `GlofasEwdsError` naming its dimensions.
  `forecast_peaks` on an ensemble file is the peak over all members.

## [0.1.0] - 2026-11-04

### Added

- `open_meteo_cell` and `declared_cell`: the GloFAS 4 cell Open-Meteo serves
  for a point (float32, rounded away from zero, one step east of the one it
  declares), and `cell_indices` to find it in a file.
- Request builders for the EWDS: `historical_request` (GloFAS 4, consolidated
  or intermediate), `forecast_request` (00 UTC control run), `fire_request`
  (`cems-fire-historical-v1`), `months`, `candidate_runs`.
- Re-runnable downloads with any `retrieve` client: `download_history`,
  `download_forecast`, `download_fire` (intermediate only on "not a valid
  combination"; `.part` then rename), and the async `EwdsClient`.
- NetCDF readers (extra `netcdf`): `discharge_series`, `forecast_peaks`,
  `fire_values` (FWI components by `long_name`).
- `percentile`, `references`, `discharge_ratio`.
- Extracted from Limen; parity on 36,637 points and on every request.

