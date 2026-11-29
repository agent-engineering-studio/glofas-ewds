from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest
from test_store_facts import faenza

import glofas_ewds
from glofas_ewds import ANSWER_RULES, Facts, GlofasEwdsError, Store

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
    assert glofas_ewds.__version__ == "0.5.0"
    assert all(hasattr(glofas_ewds, name) for name in glofas_ewds.__all__)


def test_import_needs_only_numpy() -> None:
    code = (
        "import sys, glofas_ewds\n"
        "heavy = {'netCDF4', 'cdsapi', 'httpx', 'starlette', 'matplotlib'}\n"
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
def facts(tmp_path: Path) -> Facts:
    store = Store(tmp_path)
    store.save(faenza())
    return Facts(store)


def test_check_text_against_the_facts_of_a_place(facts: Facts) -> None:
    fine = facts.check_text("faenza", "A peak of 162.7 m³/s.")
    assert fine == {"place": "faenza", "not_in_the_facts": [], "faithful": True}
    wrong = facts.check_text("faenza", "A peak of 170 m³/s.")
    assert (wrong["not_in_the_facts"], wrong["faithful"]) == (["170"], False)


def test_check_text_refuses_an_unknown_place(facts: Facts) -> None:
    with pytest.raises(GlofasEwdsError, match="no place 'roma'"):
        facts.check_text("roma", "A peak of 162.7 m³/s.")


def test_answer_rules_carry_the_rules() -> None:
    for rule in (
        "must come from a result of these functions",
        "null means not known",
        "Nothing here is an alert",
        "Facts.check_text",
    ):
        assert rule in ANSWER_RULES
    assert "reanalysis" in ANSWER_RULES
    assert "tool" not in ANSWER_RULES.lower()
