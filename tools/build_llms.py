"""``llms.txt``, ``llms-full.txt`` and the agent skill, written into the built site.

``llms.txt`` (https://llmstxt.org) is the site's index for language models:
one link per page, with what it holds. ``llms-full.txt`` is the whole
documentation as plain Markdown, with the API reference rendered from the
docstrings (the same source as the HTML reference), so an assistant reads
everything in one request. The agent skill, ``skills/glofas-ewds/SKILL.md``,
is published as is.

Run it after the site is built (``make docs`` does)::

    uv run --group docs python tools/build_llms.py

All three come from the sources on every build, so they never go stale. A
page in the nav without a description here fails the build.
"""

from __future__ import annotations

import re
import shutil
import sys
import tomllib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SITE = ROOT / "site"
SKILL = Path("skills/glofas-ewds/SKILL.md")

SUMMARY = (
    "A small, typed Python library for GloFAS, the global river model of Copernicus, and the "
    "Copernicus fire danger indices, from the Early Warning Data Store (EWDS). It builds the "
    "requests, downloads the files, reads them on the right 0.05° cell, finds the river cell of "
    "a place, compares a discharge with the river's own history and with the official 2-, 5- "
    "and 20-year thresholds, says how far the model can be trusted on a river of that size, "
    "counts the ensemble members and the runs behind a forecast peak, and serves all of it as "
    "facts to a command line, an MCP server and a page for a municipality."
)

NOTES = """\
- Install: `pip install glofas-ewds` (extras: `ewds` to download from Copernicus, `netcdf` to
  read the files and the official thresholds, `mcp` for the MCP server). Python 3.12+.
  `import glofas_ewds` needs only numpy.
- Two sources of the same GloFAS 4 numbers: the EWDS (an account, a queue of minutes, the
  source of record, reanalysis from 1979) and the public Open-Meteo flood API (no key, point by
  point, reanalysis from 1997; a third party with its own terms). `glofas-ewds init` uses
  Open-Meteo unless `--source ewds`.
- Headline limit: GloFAS does not hold flash floods. On 41 known Italian floods the reanalysis
  reached its own 2-year flow in 25 of 28 floods from long rain and 4 of 13 flash floods
  (Senigallia, 15 September 2022: 0.4 m³/s on a cell whose 2-year flood is 33.4).
- The cell matters more than anything: Open-Meteo's values belong to the cell one step east of
  the one it declares; the river of a town is rarely in the cell under the town. Use
  `open_meteo_cell`, `nearest_river`, `point_for_cell` instead of your own rounding.
- `None` means not known, never "low" and never "no flood". A discharge is the mean of a day
  on a 5 km cell from a model: not a gauge reading.
- Nothing here is an alert: the official alert is the bulletin of the civil protection."""

#: What each page of the nav holds, for llms.txt. API pages use their module docstring.
DESCRIPTIONS = {
    "index.md": "the guide: what GloFAS is, what it sees and what it does not, a quick start "
    "with no account, running it locally with Docker, the page for a municipality, the EWDS, "
    "trust, facts and the MCP server, recipes, the traps, API at a glance",
    "examples.md": "four notebooks on real data, the demo page (Docker or uv) and the MCP server",
    "benchmark.md": "41 known Italian floods and whether the model holds each, and the "
    "faithfulness set that measures what check_text lets through",
    "limen.md": "for the Limen application: what it can delete, what it still computes on "
    "GloFAS data, and what it lacks that the library has",
    "riuso.md": "in Italian, for a public body: the page on the site of a municipality, what "
    "it is not, how to install it, what stays with whoever publishes it",
    "changelog.md": "what changed in each release",
    "contributing.md": "how to contribute",
}

_INCLUDE = re.compile(r'^--8<-- "(?P<path>[^"]+)"\s*$', re.MULTILINE)
_API = re.compile(r"^::: (?P<module>[\w.]+)\s*$", re.MULTILINE)
_HTML_BLOCK = re.compile(r'^<p align="center">.*?^</p>\n', re.MULTILINE | re.DOTALL)
_ROLE = re.compile(r":(?:mod|func|class|meth|data|attr|exc):`~?([^`]+)`")


def main() -> int:
    if not SITE.is_dir():
        print(f"{SITE} is not there: build the site first", file=sys.stderr)
        return 1
    config = tomllib.loads((ROOT / "zensical.toml").read_text(encoding="utf-8"))["project"]
    url = config["site_url"].rstrip("/") + "/"
    pages = list(_pages(config["nav"]))
    (SITE / "llms.txt").write_text(llms_txt(config, url, pages), encoding="utf-8")
    (SITE / "llms-full.txt").write_text(llms_full(config, url, pages), encoding="utf-8")
    target = SITE / SKILL
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / SKILL, target)
    for written in ("llms.txt", "llms-full.txt", SKILL.as_posix()):
        print(f"site/{written}: {(SITE / written).stat().st_size:,} bytes")
    return 0


def llms_txt(config: dict[str, Any], url: str, pages: list[tuple[str, str, str]]) -> str:
    sections: dict[str, list[str]] = {}
    for group, title, file in pages:
        link = f"- [{title}]({url}{_page_url(file)}): {_describe(file)}"
        sections.setdefault(group or "Docs", []).append(link)
    lines = [f"# {config['site_name']}", "", f"> {SUMMARY}", "", NOTES]
    for heading, links in sections.items():
        lines += ["", f"## {heading}", "", *links]
    lines += [
        "",
        "## For agents",
        "",
        f"- [Full documentation as text]({url}llms-full.txt): every page above, "
        "with the API reference rendered from the docstrings",
        f"- [Agent skill]({url}{SKILL.as_posix()}): how to use the library and the traps "
        "of the data, for coding agents",
        "",
        "## Optional",
        "",
        f"- [Source code]({config['repo_url']}): the repository",
        "- [GloFAS](https://global-flood.emergency.copernicus.eu/): the Global Flood "
        "Awareness System of Copernicus",
        "- [EWDS](https://ewds.climate.copernicus.eu/): the Early Warning Data Store",
        "",
    ]
    return "\n".join(lines)


def llms_full(config: dict[str, Any], url: str, pages: list[tuple[str, str, str]]) -> str:
    parts = [f"# {config['site_name']}\n\n> {SUMMARY}\n\nSource: {url}\n"]
    for group, title, file in pages:
        if file == "changelog.md":
            continue  # long, and linked from llms.txt
        label = f"{group} / {title}" if group else title
        parts.append(f"\n\n<!-- page: {label} · {url}{_page_url(file)} -->\n\n")
        parts.append(_markdown(file))
    parts.append(f"\n\n<!-- agent skill · {url}{SKILL.as_posix()} -->\n\n")
    parts.append((ROOT / SKILL).read_text(encoding="utf-8"))
    return "".join(parts)


def _pages(nav: list[Any], group: str = "") -> Iterator[tuple[str, str, str]]:
    for item in nav:
        ((title, value),) = item.items()
        if isinstance(value, list):
            yield from _pages(value, title)
        else:
            yield group, title, value


def _page_url(file: str) -> str:
    return "" if file == "index.md" else file.removesuffix(".md") + "/"


def _source(file: str) -> str:
    return (DOCS / file).read_text(encoding="utf-8")


def _describe(file: str) -> str:
    if file in DESCRIPTIONS:
        return DESCRIPTIONS[file]
    api = _API.search(_source(file))
    if api is None:
        raise ValueError(f"tools/build_llms.py: no description for {file}, add it to DESCRIPTIONS")
    doc = _module(api["module"]).docstring
    if doc is None:
        raise ValueError(f"tools/build_llms.py: {api['module']} has no docstring, describe {file}")
    return _plain(doc.value.split("\n", 1)[0].rstrip("."))


def _markdown(file: str) -> str:
    text = _source(file)
    text = _INCLUDE.sub(lambda m: (ROOT / m["path"]).read_text(encoding="utf-8"), text)
    text = _API.sub(lambda m: api_markdown(m["module"]), text)
    return _HTML_BLOCK.sub("", text).strip() + "\n"


# The API reference, from the same docstrings mkdocstrings renders.


def _module(name: str) -> Any:
    import griffe

    return griffe.load(name, search_paths=[str(ROOT / "src")])


def api_markdown(name: str) -> str:
    module = _module(name)
    out = [f"## `{name}`", ""]
    if module.docstring:
        out += [_plain(module.docstring.value), ""]
    for member in _public(module):
        out += _member(member, level=3)
    return "\n".join(out)


def _plain(text: str) -> str:
    """Docstring markup as Markdown: Sphinx roles and ``double`` backticks as code."""
    return _ROLE.sub(r"`\1`", text).replace("``", "`")


def _public(obj: Any) -> list[Any]:
    return [
        m
        for n, m in obj.members.items()
        if not n.startswith("_") and not m.is_alias and (m.is_function or m.is_class or m.docstring)
    ]


def _member(member: Any, *, level: int, owner: str = "") -> list[str]:
    hashes = "#" * level
    name = f"{owner}.{member.name}" if owner else member.name
    if member.is_class:
        head = f"class {name}({_params(member)})"
    elif member.is_function:
        prefix = "async " if "async" in member.labels else ""
        returns = f" -> {member.returns}" if member.returns else ""
        head = f"{prefix}{name}({_params(member)}){returns}"
    else:
        annotation = f": {member.annotation}" if member.annotation else ""
        head = f"{name}{annotation}"
    out = [f"{hashes} `{head}`", ""]
    if member.docstring:
        out += [_plain(member.docstring.value), ""]
    if member.is_class:
        for sub in _public(member):
            if sub.is_function or sub.docstring:
                out += _member(sub, level=level + 1, owner=member.name)
    return out


def _params(obj: Any) -> str:
    import griffe

    params = [p for p in obj.parameters if p.name not in ("self", "cls")]
    text: list[str] = []
    star = False
    for p in params:
        if p.kind is griffe.ParameterKind.keyword_only and not star:
            text.append("*")
            star = True
        if p.kind is griffe.ParameterKind.var_positional:
            star = True
        item = {"var_positional": "*", "var_keyword": "**"}.get(p.kind.name, "") + p.name
        if p.annotation is not None:
            item += f": {p.annotation}"
        if p.default is not None:
            item += f" = {p.default}"
        text.append(item)
    return ", ".join(text)


if __name__ == "__main__":
    raise SystemExit(main())
