# Security

If you find a vulnerability, do not open a public issue: use the private
report of the repository ("Report a vulnerability" in the Security tab), with
the version, the steps to reproduce it and what it allows. You will get an
answer within 7 days.

What the project handles, to judge a report:

- **No personal data and no accounts.** The library reads model data of
  Copernicus; the demo has no login, sets no cookie and stores nothing about
  its visitors.
- **One key, and only for one source.** The EWDS key (`CDSAPI_KEY`, or
  `~/.cdsapirc`) is read only by `--source ewds`, `EwdsClient` and the live
  tests. It lives in `.env` or in the environment; `.env` is never committed.
  The default source (Open-Meteo), the threshold files, the MCP server, the
  notebooks and the demo need no key.
- **The demo answers anyone who reaches it.** Its API (`demo/api.py`) takes
  one input, the id of a place, and reads a JSON file of the store: it asks
  the network nothing. Put a reverse proxy with HTTPS in front of it before
  you publish it.
- **The MCP server over HTTP has no authentication.** `glofas-ewds mcp --http`
  listens on 127.0.0.1 by default, and Docker Compose publishes it on
  127.0.0.1 only. It serves the facts of the store to whoever can reach the
  port: do not expose it to a network you do not trust.
- **Jupyter in Docker runs without a token**, published on 127.0.0.1 only:
  it is for your own machine.

Whoever hosts the demo stays responsible for HTTPS, for running
`glofas-ewds update` (a page with old data says so, but stays old) and for
keeping the images up to date.
