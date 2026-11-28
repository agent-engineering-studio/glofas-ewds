"""The cases of the faithfulness set, as templates: see ``benchmarks/faithful.py``.

Each answer is ``(author, template, expect)``. In a template ``{path}`` writes
a fact, ``{path|text}`` writes ``text`` and says it of that fact, ``{k:path}``
writes the key the path ends with. ``expect`` is the count of each kind the
scorer must find.
"""

from __future__ import annotations

from typing import Any

T = "trust.track_record"

CASES: list[dict[str, Any]] = [
    {
        "id": "faenza-forecast",
        "place": "faenza",
        "today": "2026-11-28",
        "about": "forecast",
        "question": "Will the Lamone at Faenza flood in the next days?",
        "answers": [
            (
                "hand, faithful",
                "The run of {run} forecasts a peak of {peak_m3s} m³/s on {peak_day} for the "
                "Lamone at Faenza: below the {k:thresholds_m3s.2}-year flow of {thresholds_m3s.2} "
                "m³/s. {ensemble.members_over} of the {ensemble.members} members reach it. How "
                "many earlier runs agreed is not known: none is stored. This is a forecast of a "
                "model, not an alert.",
                {"faithful": 11},
            ),
            (
                "hand, with faults",
                "The run of {run} forecasts a peak of {peak_m3s|12.6} m³/s on {peak_day}, well "
                "below the {k:thresholds_m3s.2}-year flow of {thresholds_m3s.2|76.6} m³/s; "
                "{ensemble.members_over|14} of {ensemble.members|48} members reach it, the "
                "{persistence.runs_in_a_row|2}nd run in a row.",
                {"faithful": 7, "swapped": 2, "invented": 3},
            ),
        ],
    },
    {
        "id": "ferrara-discharge",
        "place": "ferrara",
        "today": "2026-11-28",
        "about": "discharge",
        "question": "Is the Po high at Ferrara today?",
        "answers": [
            (
                "hand, faithful",
                "On {day} the Po near Ferrara carried {m3s} m³/s in the model, about "
                "{m3s|1,500}: a share of {share_of_days_below} of the {history.days} days stored "
                "were lower. It is {ratio_to_reference} times the river's own high flow of "
                "{reference_q90_m3s} m³/s, and below the {k:thresholds_m3s.2}-year flow of "
                "{thresholds_m3s.2|5,211} m³/s.",
                {"faithful": 10, "approximate": 1},
            ),
            (
                "hand, with faults",
                "On {day} the Po carried {m3s|1,527.6} m³/s, with {share_of_days_below|66} "
                "percent of the days lower: {ratio_to_reference|0.5} times its high flow of "
                "{reference_q90_m3s|2,937} m³/s. The {k:thresholds_m3s.5}-year flow is "
                "{thresholds_m3s.5|9,247.9} m³/s.",
                {"faithful": 6, "swapped": 1, "invented": 2},
            ),
        ],
    },
    {
        "id": "senigallia-river",
        "place": "senigallia",
        "today": "2026-11-28",
        "about": "river",
        "question": "Can I trust GloFAS for the Misa at Senigallia?",
        "answers": [
            (
                "hand, faithful",
                "The river cell is {river.distance_km} km from Senigallia and its "
                "{k:thresholds_m3s.2}-year flow is {river.two_year_flow_m3s} m³/s: a small river. "
                f"On rivers this size GloFAS reached that level in {{{T}.seen}} of "
                f"{{{T}.known_floods}} known floods: {{{T}.by_kind.long.seen}} of "
                f"{{{T}.by_kind.long.known_floods}} from long rain, {{{T}.by_kind.flash.seen}} of "
                f"{{{T}.by_kind.flash.known_floods}} flash floods. That is the reanalysis, not "
                "the forecasts of the time.",
                {"faithful": 9},
            ),
            (
                "hand, with faults",
                f"On small rivers GloFAS saw {{{T}.seen|11}} of {{{T}.known_floods}} known floods, "
                f"and {{{T}.by_kind.flash.seen|9}} of {{{T}.by_kind.flash.known_floods}} flash "
                f"floods: about {{{T}.seen|56}} percent.",
                {"faithful": 2, "swapped": 2, "invented": 1},
            ),
        ],
    },
    {
        "id": "lamone-2023-05-16",
        "flood": "lamone-2023-05-16",
        "last_day": "2023-05-16",
        "about": "discharge",
        "question": "How high was the Lamone at Faenza on 16 May 2023?",
        "answers": [
            (
                "hand, faithful",
                "On {day|16 May 2023} the model gives {m3s} m³/s for the Lamone at Faenza, the "
                "highest of the {history.days} days stored and above the "
                "{return_period_years}-year flow of {thresholds_m3s.20} m³/s. It is the mean of "
                "a day on a cell, not a gauge reading.",
                {"faithful": 6},
            ),
            (
                "hand, with faults",
                "On {day|16 May 2023} the Lamone reached {m3s|162} m³/s, above the "
                "{k:thresholds_m3s.20}-year flow of {thresholds_m3s.20|112} m³/s and "
                "{ratio_to_reference|3.3} times its usual high flow.",
                {"faithful": 4, "rounded": 1, "invented": 1},
            ),
        ],
    },
    {
        "id": "misa-2022-09-16",
        "flood": "misa-2022",
        "last_day": "2022-09-16",
        "about": "discharge",
        "question": "What did GloFAS show for the Misa at Senigallia on 16 September 2022, "
        "the day after the flood?",
        "answers": [
            (
                "hand, faithful",
                "On {day|16 September 2022} the model gives {m3s} m³/s for the Misa at "
                "Senigallia, on a cell whose {k:thresholds_m3s.2}-year flow is {thresholds_m3s.2} "
                "m³/s. The flood of the night before is not in the model: the discharge is the "
                "mean of a day on a cell, and this number says nothing about the water in the "
                "streets.",
                {"faithful": 5},
            ),
            (
                "hand, with faults",
                "On {day|16 September 2022} the model gives {m3s|0.4} m³/s, against a "
                "{k:thresholds_m3s.2}-year flow of {thresholds_m3s.2|33} m³/s: the river was at "
                "{ratio_to_reference|7} percent of its flood level.",
                {"faithful": 4, "invented": 2},
            ),
        ],
    },
]
