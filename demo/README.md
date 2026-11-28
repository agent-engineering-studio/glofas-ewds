# The demo: a page for a municipality

The river of a place, how far GloFAS can be trusted there, the last discharge
against the river's own history, the forecast peak and its return period.

```bash
docker compose up      # http://localhost:3008
make demo              # the same with uv and Node
```

- `api.py`: three URLs over `glofas_ewds.Facts`, reading the store on disk.
- `web/`: the page (Next.js, Bootstrap Italia, Italian and English). It
  computes no number: it shows what the API gives.
- `places/`: the six places the demo starts with, with their river cell and
  official thresholds already found. `scripts/fetch-data.sh` copies them into
  the store and downloads their data from Open-Meteo.

Your own town: `glofas-ewds init --place "Name,lon,lat"`, then
`GLOFAS_EWDS_PLACE=name` (or `?place=name` in the address). Keep it fresh with
`glofas-ewds update` once a day.

It is not an alert service, and is not meant to become one: no flooded areas,
no rain, no risk level. See `SECURITY.md` before you publish it.
