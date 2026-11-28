from __future__ import annotations

import ast
import asyncio
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from mcp.server.mcpserver.exceptions import ToolError
from test_store_facts import faenza

import glofas_ewds
from glofas_ewds import Facts, Store
from glofas_ewds.mcp_server import INSTRUCTIONS, MCP_PORT, _guard, create_server

SRC = Path(glofas_ewds.__file__).parent
#: What no module of this package may import: the application and the sister libraries.
BANNED = {
    "limen",
    "limen_core",
    "dpc_radar",
    "fwi_chain",
    "effis_client",
    "egms_client",
    "firms_client",
    "copernicus_ems",
    "ingv_shakemap",
    "ispra_idrogeo",
    "rainfall_thresholds",
}


def test_version_is_exposed() -> None:
    assert glofas_ewds.__version__ == "0.4.0"
    assert all(hasattr(glofas_ewds, name) for name in glofas_ewds.__all__)


def test_import_needs_only_numpy() -> None:
    code = (
        "import sys, glofas_ewds\n"
        "heavy = {'netCDF4', 'cdsapi', 'mcp', 'httpx', 'starlette', 'matplotlib'}\n"
        "print(sorted(heavy & {m.split('.')[0] for m in sys.modules}))"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "[]"


def test_no_module_imports_a_sister_library_or_limen() -> None:
    found: dict[str, set[str]] = {}
    for path in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = [node.module]
            hit = {n.split(".")[0] for n in names} & BANNED
            if hit:
                found[path.name] = hit
    assert found == {}


@pytest.fixture
def server(tmp_path: Path) -> Any:
    store = Store(tmp_path)
    store.save(faenza())
    made = create_server(lambda: store)
    return made


def call(server: Any, name: str, **arguments: Any) -> Any:
    result = asyncio.run(server.call_tool(name, arguments))
    return result.structured_content if hasattr(result, "structured_content") else result


def test_the_tools_are_the_facts(server: Any, tmp_path: Path) -> None:
    tools = asyncio.run(server.list_tools())
    assert sorted(t.name for t in tools) == [
        "check_text",
        "discharge",
        "forecast",
        "places",
        "river",
        "summary",
    ]
    assert all(t.description for t in tools)
    facts = Facts(Store(tmp_path))
    assert call(server, "places")["count"] == 1
    assert call(server, "river", place="faenza") == facts.river("faenza")
    assert call(server, "forecast", place="faenza")["peak_m3s"] == 162.7
    assert call(server, "discharge", place="faenza")["m3s"] == 60.0
    assert set(call(server, "summary", place="faenza")) == {
        "today",
        "river",
        "discharge",
        "forecast",
    }


def test_check_text_is_a_tool(server: Any) -> None:
    fine = call(server, "check_text", place="faenza", text="A peak of 162.7 m³/s.")
    assert fine == {"place": "faenza", "not_in_the_facts": [], "faithful": True}
    wrong = call(server, "check_text", place="faenza", text="A peak of 170 m³/s.")
    assert (wrong["not_in_the_facts"], wrong["faithful"]) == (["170"], False)


def test_what_the_library_refuses_reaches_the_agent(server: Any) -> None:
    with pytest.raises(ToolError, match="no place 'roma'"):
        _guard(lambda: Facts(Store(Path("/nonexistent"))).river("roma"))
    with pytest.raises(Exception, match="no place 'roma'"):
        call(server, "river", place="roma")


def test_the_default_store_is_the_data_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DATA_ROOT", str(tmp_path))
    assert call(create_server(), "places")["count"] == 0


def test_instructions_carry_the_rules() -> None:
    for rule in (
        "must come from a tool result",
        "null means not known",
        "Nothing here is an alert",
    ):
        assert rule in INSTRUCTIONS
    assert "reanalysis" in INSTRUCTIONS
    assert MCP_PORT == 8773
