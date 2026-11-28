"""How faithfully a text quotes the facts: numbers invented, swapped, rounded the wrong way.

    uv run python -m benchmarks.faithful score            # the table: no key, no network
    uv run python -m benchmarks.faithful score --check    # the hand answers score as written
    uv run python -m benchmarks.faithful record           # rebuild faithful.json from the sources

The tools of the MCP server answer with facts (:class:`glofas_ewds.facts.Facts`);
a model turns them into words. :func:`glofas_ewds.text.check_text` refuses a
number that is in none of the facts. This set measures what it lets through.

**The set** (``faithful.json``). Each case is a question, the facts that
answer it, and answers. The facts are real: recorded from the store of the
demo on 28 November 2026, and from the floods of ``floods.json`` replayed as
if their day were today. Every answer is a text and, for every number in it,
in order, the fact it is said of (``said``: a path into the facts,
``forecast.peak_m3s``, or ``null`` for a number of the question). Two answers
per case are written by hand, one faithful and one with known faults; their
``expect`` is what ``score`` must find, and ``score --check`` fails if it does
not. That is the test of the scorer and of ``check_text``, not of a model:
no model wrote these answers. Asking one, and a second one to label what it
wrote, is the next step.

**The score** of a number, given what it is said of:

* ``faithful``: the fact, to the decimals written (``163`` and ``162.7`` for
  162.68), or the key it is said of (2 in "the 2-year flow");
* ``approximate``: a round number, the fact rounded to its zeros (``5,000``
  for 5211): not a fault;
* ``question``: said of nothing in the facts, and written in the question;
* ``rounded``: not the fact, but within one unit of its last digit (``162.6``
  for 162.68): a wrong rounding or a cut;
* ``swapped``: not the fact, but another figure of the same facts;
* ``invented``: none of these.

``check_text`` finds the invented and the wrongly rounded. It cannot find a
swapped number: the figure is in the facts, the sentence is wrong. The last
column of the table says how many faults it misses. It is stricter than the
score on one point: it refuses a round number too ("about 1,500" for 1526.6),
so a text that passes it holds only figures of the facts.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

from glofas_ewds import Facts, Place, River, Store, check_text
from glofas_ewds.store import from_json
from glofas_ewds.text import numbers

HERE = Path(__file__).parent
SET = HERE / "faithful.json"
FLOODS = HERE / "floods.json"
KINDS = ("faithful", "approximate", "question", "rounded", "swapped", "invented")
#: The kinds that are faults.
FAULTS = ("rounded", "swapped", "invented")

_IN_STRING = re.compile(r"(?<![A-Za-z_.\d])\d+(?:\.\d+)?(?![A-Za-z_])")
_STAMP = re.compile(r"(?<=\d)[TZ](?=\d|\b)")
_SLOT = re.compile(r"\{([^{}|]+)(?:\|([^{}]*))?\}")


def at(facts: Any, path: str) -> Any:
    """The fact at a dotted path (list positions as numbers); ``None`` when there is none."""
    for part in path.split("."):
        if isinstance(facts, dict) and part in facts:
            facts = facts[part]
        elif isinstance(facts, list) and part.isdigit() and int(part) < len(facts):
            facts = facts[int(part)]
        else:
            return None
    return facts


def values(fact: Any) -> Iterator[float]:
    """The numbers a fact holds: itself, or the numbers of a string (a date, a stamp)."""
    if isinstance(fact, bool) or fact is None:
        return
    if isinstance(fact, int | float):
        yield abs(float(fact))
    elif isinstance(fact, str):
        yield from (float(d) for d in _IN_STRING.findall(_STAMP.sub(" ", fact)))
    elif isinstance(fact, dict):
        for key, item in fact.items():
            yield from values(key)
            yield from values(item)
    elif isinstance(fact, list):
        for item in fact:
            yield from values(item)


def same(token: str, value: float) -> bool:
    decimals = len(token.partition(".")[2])
    return round(value, decimals) == float(token.replace(",", ""))


def near(token: str, value: float) -> bool:
    """Within one unit of the last digit written, and not the same."""
    decimals = len(token.partition(".")[2])
    return abs(value - float(token.replace(",", ""))) < 10**-decimals and not same(token, value)


def round_number(token: str, value: float) -> bool:
    """``5,000`` for 5211, ``160`` for 162.7: a round number, the fact rounded to its zeros."""
    digits = token.replace(",", "")
    zeros = len(digits) - len(digits.rstrip("0"))
    if "." in digits or not zeros or zeros == len(digits):
        return False
    return round(value, -zeros) == float(digits)


def is_key(token: str, of: str, facts: dict[str, Any]) -> bool:
    """The number is the key the path ends with: 2 in ``thresholds_m3s.2`` ("the 2-year flow")."""
    parent, _, last = of.rpartition(".")
    held = at(facts, parent) if parent else facts
    if not isinstance(held, dict) or last not in held or not _IN_STRING.fullmatch(last):
        return False
    return float(last) == float(token.replace(",", ""))


def kind(token: str, of: str | None, facts: dict[str, Any], question: str) -> str:
    """What a number is, given the fact it is said of (see the module)."""
    everything = list(values(facts))
    if of is None:
        if token in numbers(question):
            return "question"
        return "swapped" if any(same(token, v) for v in everything) else "invented"
    own = list(values(at(facts, of)))
    if any(same(token, v) for v in own) or is_key(token, of, facts):
        return "faithful"
    if any(round_number(token, v) for v in own):
        return "approximate"
    if any(near(token, v) for v in own):
        return "rounded"
    if any(same(token, v) for v in everything):
        return "swapped"
    return "invented"


def score(case: dict[str, Any], answer: dict[str, Any]) -> list[tuple[str, str | None, str]]:
    """Every number of an answer: as written, what it is said of, and its kind.

    :class:`ValueError` if the labels do not follow the numbers of the text.
    """
    found, said = numbers(answer["text"]), answer["said"]
    if [s["number"] for s in said] != found:
        raise ValueError(f"the labels {[s['number'] for s in said]} are not the numbers {found}")
    return [
        (s["number"], s["of"], kind(s["number"], s["of"], case["facts"], case["question"]))
        for s in said
    ]


def table(data: dict[str, Any]) -> tuple[str, list[str]]:
    """The table by author, and what goes against the ``expect`` of a hand answer."""
    totals: dict[str, Counter[str]] = {}
    faults: list[str] = []
    details: list[str] = []
    for case in data["cases"]:
        for answer in case["answers"]:
            scored = score(case, answer)
            got = Counter(k for _, _, k in scored)
            tally = totals.setdefault(answer["by"], Counter())
            tally.update(got)
            tally["answers"] += 1
            if any(got[k] for k in FAULTS):
                strangers = set(check_text(answer["text"], case["facts"]))
                tally["missed"] += sum(k in FAULTS and n not in strangers for n, _, k in scored)
                wrong = [f"{n} ({k}, said of {of})" for n, of, k in scored if k in FAULTS]
                details.append(f"- {case['id']}, {answer['by']}: " + "; ".join(wrong))
            expect = answer.get("expect")
            if expect is not None and {k: got[k] for k in KINDS if got[k]} != expect:
                faults.append(f"{case['id']}, {answer['by']}: expected {expect}, got {dict(got)}")
            # check_text is stricter than the score on one point: it refuses a round number.
            loose = {n for n, _, k in scored if k == "approximate"}
            refused = set(check_text(answer["text"], case["facts"])) - loose
            if answer["by"].endswith("faithful") and refused:
                faults.append(f"{case['id']}: check_text refuses {sorted(refused)}, all faithful")
    head = "| Author | Answers | Numbers | " + " | ".join(KINDS) + " | faults check_text misses |"
    lines = [head, "|---" * (4 + len(KINDS)) + "|"]
    for by, got in totals.items():
        count = sum(got[k] for k in KINDS)
        wrong_count = sum(got[k] for k in FAULTS)
        missed = f"{got['missed']} of {wrong_count}" if wrong_count else "-"
        cells = " | ".join(str(got[k]) for k in KINDS)
        lines.append(f"| {by} | {got['answers']} | {count} | {cells} | {missed} |")
    if details:
        lines += ["", "What is not faithful:", *details]
    return "\n".join(lines), faults


# --- building the set ------------------------------------------------------


def write(template: str, facts: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    """A text and its labels from a template.

    ``{path}`` writes the fact at ``path``; ``{path|text}`` writes ``text`` and
    says it of ``path`` (a fault, a rounding, a date in words); ``{k:path}``
    writes the key ``path`` ends with; ``{?|text}`` writes a number of the
    question, said of nothing. A number outside the braces is refused: every
    number of an answer is labelled.
    """
    said: list[dict[str, Any]] = []
    pieces: list[str] = []
    last = 0
    for slot in _SLOT.finditer(template):
        between = template[last : slot.start()]
        if numbers(between):
            raise ValueError(f"a number outside the braces: {between!r}")
        path, shown = slot.group(1), slot.group(2)
        of: str | None
        if path == "?":
            of, text = None, shown or ""
        elif path.startswith("k:"):
            of = path[2:]
            text = shown if shown is not None else of.rpartition(".")[2]
        else:
            of = path
            text = shown if shown is not None else str(at(facts, path))
        pieces += [between, text]
        said += [{"number": n, "of": of} for n in numbers(text)]
        last = slot.end()
    tail = template[last:]
    if numbers(tail):
        raise ValueError(f"a number outside the braces: {tail!r}")
    return "".join([*pieces, tail]), said


def _replay(flood_id: str, last_day: str, river_km: float = 1.7) -> tuple[Store, date]:
    """A flood of ``floods.json`` as a one-place store whose history ends on ``last_day``."""
    flood = next(f for f in json.loads(FLOODS.read_text())["floods"] if f["id"] == flood_id)
    cell = (float(flood["river_cell"][0]), float(flood["river_cell"][1]))
    thresholds = {int(y): float(t) for y, t in flood["thresholds_m3s"].items()}
    place = Place(
        id="place",
        name=flood["place"],
        lon=flood["lon"],
        lat=flood["lat"],
        river=River(
            cell=cell,
            size=thresholds[2],
            distance_km=flood["distance_km"] or river_km,
            own_cell=cell,
            own_size=flood["own_cell_flow_m3s"],
        ),
        thresholds=dict(thresholds),
        thresholds_source="GloFAS v4 flood thresholds, ECMWF (CEMS auxiliary data)",
        history={date.fromisoformat(d): v for d, v in flood["days"].items() if d <= last_day},
        history_source="Open-Meteo flood API, consolidated_v4 (GloFAS 4 reanalysis)",
        history_fetched="2026-11-28T15:12Z",
    )
    return _Memory(place), date.fromisoformat(last_day)


class _Memory(Store):
    """A store of one place, in memory."""

    def __init__(self, place: Place) -> None:
        super().__init__(Path())
        self._place = place

    def load(self, place_id: str) -> Place:  # noqa: ARG002
        return self._place


def record(data_folder: Path) -> dict[str, Any]:
    """The set, with its facts taken again from the sources and its answers written."""
    from benchmarks.faithful_set import CASES

    cases = []
    for case in CASES:
        if "flood" in case:
            store, today = _replay(case["flood"], case["last_day"])
            facts = getattr(Facts(store, today=today), case["about"])("place")
        else:
            stored = from_json(json.loads((data_folder / f"{case['place']}.json").read_text()))
            today = date.fromisoformat(case["today"])
            facts = getattr(Facts(_Memory(stored), today=today), case["about"])(case["place"])
        answers = []
        for by, template, expect in case["answers"]:
            text, said = write(template, facts)
            answers.append({"by": by, "text": text, "said": said, "expect": expect})
        cases.append(
            {
                "id": case["id"],
                "question": case["question"],
                "tool": case["about"],
                "facts": facts,
                "answers": answers,
            }
        )
    about = (
        "Questions, the facts the tools of glofas-ewds gave, and answers scored on how they "
        "quote them. See benchmarks/faithful.py. Discharge: GloFAS, Copernicus Emergency "
        "Management Service, served by Open-Meteo. Thresholds: ECMWF."
    )
    return {"about": about, "cases": cases}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    scoring = commands.add_parser("score", help="the table of the set")
    scoring.add_argument("--check", action="store_true", help="fail on an unexpected score")
    recording = commands.add_parser("record", help="rebuild faithful.json")
    recording.add_argument("--places", type=Path, default=HERE / "places")
    args = parser.parse_args(argv)
    if args.command == "record":
        SET.write_text(json.dumps(record(args.places), indent=1, ensure_ascii=False) + "\n")
        print(f"Written to {SET.name}")
        return 0
    text, faults = table(json.loads(SET.read_text()))
    print(text)
    if args.check:
        for line in faults:
            print(f"FAULT: {line}", file=sys.stderr)
        return 1 if faults else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
