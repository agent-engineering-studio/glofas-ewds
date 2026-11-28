"""The MCP server: the rivers of a store as tools an assistant can call.

``glofas-ewds mcp`` speaks the Model Context Protocol on standard input and
output; ``glofas-ewds mcp --http`` serves it on a port (8773 by default). It
needs the ``mcp`` extra (``pip install "glofas-ewds[mcp]"``) and no key: it
reads the store that ``glofas-ewds init`` and ``update`` filled, and never
the network. To add it to Claude Code::

    claude mcp add glofas-ewds -- uvx --from "glofas-ewds[mcp]" glofas-ewds mcp

The tools are the methods of :class:`glofas_ewds.facts.Facts`:

* ``places``: the places of the store, and how old their data are.
* ``river``: the river cell of a place, its thresholds, how far to trust it.
* ``discharge``: the last day of discharge against the place's own history.
* ``forecast``: the forecast peak, its return period, the members and the runs behind it.
* ``summary``: all three for one place.
* ``check_text``: the numbers of a text that are not in the facts of a place.

The model words the answer, it does not compute it: every result names its
source, when it was fetched and how many days old it is.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from glofas_ewds.errors import GlofasEwdsError
from glofas_ewds.facts import Facts
from glofas_ewds.local import data_folder
from glofas_ewds.store import Store
from glofas_ewds.text import check_text as strangers

#: The port of ``glofas-ewds mcp --http``.
MCP_PORT = 8773

INSTRUCTIONS = """\
River discharge from GloFAS 4, the global flood model of Copernicus, for the
places someone stored on this machine. The data are read from disk, not from
the network: they are as old as their last download.

Rules for whoever answers with these tools:

- Every number you give must come from a tool result. Do not estimate, add
  up, convert or extrapolate numbers yourself. A share is written as in the
  result (0.61), not turned into a percentage.
- Say how old the data are: each result has "age_days", "fetched" and
  "source". If the forecast run is more than a day old, say so first.
- null means not known. It is never "low" and never "no flood".
- The discharge is the mean of a day on a cell of about 5 km, from a model:
  it is not a gauge reading, and a flood of a few hours is not in it.
- "trust" says how far GloFAS can be trusted on a river of that size, with
  the known floods it saw ("track_record"). Those counts are of the
  reanalysis, not of the forecasts issued at the time: quote them as such.
  If the level is "poor" or "none", say it before any number.
- "forecast" is a forecast: present it as one, with its run. "ensemble" is
  how many of the members reach the 2-year flow; "persistence" is how many
  runs in a row forecast it, or null when no earlier run is stored. They
  are facts about the forecast, not a probability of flooding.
- "return_period_years" is the longest official GloFAS threshold the value
  reaches (2, 5 or 20 years), in the model's own world. When it is null,
  read "below_two_year_flow": true is below the 2-year flow, null is not
  known.
- Nothing here is an alert. The official alert is the bulletin of the civil
  protection. For danger to people, point to it and to 112.

Data: GloFAS, Copernicus Emergency Management Service (CEMS), served by the
Early Warning Data Store or by Open-Meteo: each result names which.
"""


def create_server(store: Callable[[], Store] | None = None) -> MCPServer[Any]:
    """The MCP server, its tools bound to one :class:`glofas_ewds.facts.Facts`.

    ``store`` builds the store on the first call (default: the store of
    :func:`glofas_ewds.local.data_folder`).
    """
    from glofas_ewds import __version__

    state: dict[str, Facts] = {}

    def facts() -> Facts:
        if "facts" not in state:
            state["facts"] = Facts((store or (lambda: Store(data_folder())))())
        return state["facts"]

    server: MCPServer[Any] = MCPServer(
        name="glofas-ewds",
        title="River discharge (GloFAS 4)",
        instructions=INSTRUCTIONS,
        website_url="https://agentengineering.it/glofas-ewds/",
        version=__version__,
    )

    @server.tool()
    def places() -> dict[str, Any]:
        """The places of the store: id, name, position, and how old their data are.

        Start here: the other tools take the ``id`` of a place.
        """
        return _guard(lambda: facts().places())

    @server.tool()
    def river(place: str) -> dict[str, Any]:
        """The river cell of a place: where it is, its official 2-, 5- and
        20-year flows, and how far GloFAS can be trusted on a river that size.

        ``river`` null means GloFAS models no river within reach of the place.
        """
        return _guard(lambda: facts().river(place))

    @server.tool()
    def discharge(place: str) -> dict[str, Any]:
        """The last day of discharge of a place's river, in m³/s, against its own history.

        ``share_of_days_below`` is the share (0 to 1) of the stored days that
        were lower; ``ratio_to_reference`` is the value over the river's own
        90th percentile.
        """
        return _guard(lambda: facts().discharge(place))

    @server.tool()
    def forecast(place: str) -> dict[str, Any]:
        """A forecast: the peak of the next days on a place's river, its day,
        the return period it reaches, and how many members and runs are behind it.
        """
        return _guard(lambda: facts().forecast(place))

    @server.tool()
    def summary(place: str) -> dict[str, Any]:
        """Everything about one place: its river, the last discharge, the forecast."""
        return _guard(lambda: facts().summary(place))

    @server.tool()
    def check_text(place: str, text: str) -> dict[str, Any]:
        """Check a text you wrote about a place: the numbers in it that are in
        none of the facts of that place. An empty list means every number is a fact.
        """

        def answer() -> dict[str, Any]:
            unknown = strangers(text, facts().summary(place))
            return {"place": place, "not_in_the_facts": unknown, "faithful": not unknown}

        return _guard(answer)

    return server


def run(*, http: bool = False, host: str = "127.0.0.1", port: int = MCP_PORT) -> None:
    """Serve on standard input and output, or on ``host:port`` with ``http``."""
    server = create_server()
    if http:  # pragma: no cover - a network server
        server.run("streamable-http", host=host, port=port)
    else:  # pragma: no cover - blocks on standard input
        server.run("stdio")


def _guard[T](call: Callable[[], T]) -> T:
    """What the library refuses, as an error the agent can read and act on."""
    try:
        return call()
    except (GlofasEwdsError, ValueError) as exc:
        raise ToolError(str(exc)) from exc


__all__ = ["INSTRUCTIONS", "MCP_PORT", "create_server", "run"]
