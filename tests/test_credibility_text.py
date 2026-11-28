from __future__ import annotations

import math
from datetime import date

from glofas_ewds import Credibility, check_text, credibility
from glofas_ewds.text import figures, numbers

RUN = date(2023, 5, 15)
T = {2: 49.2, 5: 76.6, 20: 112.1}
NAN = math.nan


def _members(over: int, total: int = 51, peak: float = 160.0) -> list[list[float]]:
    high, low = [10.0, peak, 80.0, 30.0], [10.0, 20.0, 15.0, 12.0]
    return [high if k < over else low for k in range(total)]


def test_the_record_counts_members_and_labels_the_control_peak() -> None:
    found = credibility(_members(31), RUN, T)
    assert found == Credibility(
        peak=160.0,
        peak_day=date(2023, 5, 16),
        years=20,
        level=49.2,
        members=51,
        members_over=31,
        share=31 / 51,
        earlier_runs=0,
        runs_in_a_row=None,
    )


def test_it_holds_facts_and_no_verdict() -> None:
    fields = set(Credibility.__dataclass_fields__)
    assert not fields & {"verdict", "score", "alert", "risk", "level_of_alert"}


def test_with_one_run_persistence_is_not_known() -> None:
    assert credibility(_members(31), RUN, T).runs_in_a_row is None  # type: ignore[union-attr]
    # A run that is not earlier does not count as one.
    same = credibility(_members(31), RUN, T, previous=[(RUN, _members(31))])
    assert same is not None
    assert (same.earlier_runs, same.runs_in_a_row) == (0, None)


def test_runs_in_a_row_stop_at_the_first_that_did_not_say_it() -> None:
    quiet = [[10.0, 12.0, 11.0, 10.0, 9.0, 9.0]]
    # The run of the 14th has the peak on the 16th, its third day; the 13th too.
    said = [[10.0, 20.0, 150.0, 60.0, 20.0, 10.0]]
    earlier = [(date(2023, 5, 13), [[5.0, 10.0, 20.0, 140.0, 50.0]]), (date(2023, 5, 14), said)]
    three = credibility(_members(31), RUN, T, previous=earlier)
    assert three is not None
    assert (three.earlier_runs, three.runs_in_a_row) == (2, 3)
    broken = credibility(_members(31), RUN, T, previous=[(date(2023, 5, 14), quiet), earlier[0]])
    assert broken is not None
    assert (broken.earlier_runs, broken.runs_in_a_row) == (2, 1)


def test_a_peak_before_this_run_is_not_this_peak() -> None:
    # Yesterday's run peaked yesterday and falls: it did not forecast today's peak.
    over_yesterday = [[150.0, 20.0, 10.0]]
    found = credibility(_members(31), RUN, T, previous=[(date(2023, 5, 14), over_yesterday)])
    assert found is not None
    assert found.runs_in_a_row == 1


def test_below_the_level_is_zero_runs_when_earlier_runs_are_known() -> None:
    low = credibility(_members(0), RUN, T, previous=[(date(2023, 5, 14), _members(31))])
    assert low is not None
    assert (low.years, low.members_over, low.share, low.runs_in_a_row) == (None, 0, 0.0, 0)
    assert low.peak == 20.0


def test_masked_members_do_not_vote() -> None:
    members = [*_members(3, total=5), [NAN, NAN, NAN, NAN]]
    found = credibility(members, RUN, T)
    assert found is not None
    assert (found.members, found.members_over, found.share) == (5, 3, 0.6)


def test_nothing_to_count_against_is_none() -> None:
    assert credibility(_members(31), RUN, {5: 76.6}) is None
    assert credibility(_members(31), RUN, {2: None}) is None
    assert credibility(_members(31), RUN, {2: 0.0}) is None
    assert credibility([[NAN, NAN]], RUN, T) is None
    single = credibility([10.0, 60.0, 20.0], RUN, T)
    assert single is not None
    assert (single.members, single.years) == (1, 2)


FACTS = {
    "peak_m3s": 162.68,
    "peak_day": "2023-05-16",
    "thresholds_m3s": {"2": 49.2, "5": 76.6, "20": 112.1},
    "ensemble": {"members": 51, "members_over": 31, "share": 0.61},
    "known": True,
    "nothing": None,
    "runs": [3, [1.5]],
    "fetched": "2026-11-28T15:04Z",
    "source": "Open-Meteo flood API, seamless_v4 (GloFAS 4)",
}


def test_numbers_as_written() -> None:
    assert numbers("3,510 m³/s on 2023-05-16, the 2nd of v4: 0.61") == [
        "3,510",
        "2023",
        "05",
        "16",
        "2",
        "0.61",
    ]
    assert sorted(figures(FACTS)) == sorted(
        [
            162.68,
            2023,
            5,
            16,
            2,
            49.2,
            5,
            76.6,
            20,
            112.1,
            51,
            31,
            0.61,
            3,
            1.5,
            2026,
            11,
            28,
            15,
            4,
            4,
        ]
    )


def test_check_text_finds_the_numbers_that_are_not_facts() -> None:
    fine = (
        "On 16 May 2023 the peak is 162.7 m³/s (163 rounded), above the 20-year flow of 112.1: "
        "31 of 51 members, a share of 0.61."
    )
    assert check_text(fine, FACTS) == []
    assert check_text("The peak is 160 m³/s, 61% of members, in 3 runs.", FACTS) == ["160", "61"]
    assert check_text("Nothing here: None, true.", FACTS) == []
