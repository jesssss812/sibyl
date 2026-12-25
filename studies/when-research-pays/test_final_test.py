"""Checks of the final test on made-up events whose answer is known. No data needed."""

import numpy as np
import pytest
from explore import resamples
from final_test import CUT, LABELLERS, disagreement, gap, majority, report, verdict

SURELY, MAYBE, NEVER = (np.array([mid, *np.linspace(low, high, 1000)]) for mid, low, high in
                        ((0.2, 0.1, 0.3), (0.1, -0.1, 0.3), (-0.2, -0.3, -0.1)))  # fmt: skip


def test_verdicts_match_the_table_in_the_readme():
    assert verdict(SURELY, SURELY) == "THE RULE HOLDS"
    assert verdict(SURELY, MAYBE) == verdict(SURELY, NEVER) == "PROMISING, NOT CONFIRMED"
    assert verdict(MAYBE, SURELY) == verdict(NEVER, SURELY) == verdict(NEVER, NEVER) == "THE RULE FAILS"


def test_the_majority_label_wins_and_bad_labels_are_refused():
    def row(*votes: str) -> dict[str, str]:
        return {"event_id": "1", **dict(zip(LABELLERS, votes, strict=True))}

    assert majority(row("yes", "no", "yes")) is True and majority(row("no", "no", "yes")) is False
    assert majority(row("", "", "")) is None
    with pytest.raises(ValueError):
        majority(row("yes", "", "no"))


def test_gap_compares_averages_and_counts_repeats():
    yes, value = np.array([True, True, False]), np.array([4.0, 2.0, 1.0])
    draws = gap(yes, value, np.array([[1.0, 1.0, 1.0], [2.0, 0.0, 1.0], [0.0, 0.0, 3.0]]))
    assert draws[:2].tolist() == [2.0, 3.0] and np.isnan(draws[2])


def test_disagreement_uses_one_try_and_skips_a_date_with_one_model():
    def cell(model: str, step: int, p: float) -> dict:
        return {"model": model, "step": step, "none": {0: np.array([p, 1 - p]), 1: np.array([0.5, 0.5])}}

    cells = [cell("a", 0, 0.4), cell("b", 0, 0.6), cell("a", 1, 0.9)]
    assert np.isclose(disagreement(cells, 0), 2 * 0.1**2) and disagreement(cells, 1) == 0
    assert disagreement(cells[:1], 0) == 0


def made_up(gain_yes: float, gain_no: float, rng: np.random.Generator, n: int = 200) -> list[dict]:
    events = []
    for i in range(n):
        yes = i % 2 == 0
        got = {k: (gain_yes if yes else gain_no) + rng.normal(0, 0.1) for k in ("market", "outcome")}
        got |= {"uncertainty": rng.random()}
        events.append({"yes": yes, "group": str(i), "all": got, "half": [got, got], "usd": {"none": 1.0, "baseline": 10.0, "every": 5.0},
                       "checks": [got | {"apart": CUT * 2 if i % 4 == 0 else 0.0}] * 4})  # fmt: skip
    return events


def lines_for(gain_yes: float, gain_no: float) -> str:
    rng = np.random.default_rng(3)
    events = made_up(gain_yes, gain_no, rng)
    return "\n".join(report(events, resamples([e["group"] for e in events], rng)))


def test_a_signal_that_works_passes_and_one_that_does_not_fails():
    assert "VERDICT: THE RULE HOLDS" in lines_for(0.2, 0.0)
    assert "VERDICT: THE RULE FAILS" in lines_for(0.1, 0.1)
    assert "VERDICT: THE RULE FAILS" in lines_for(0.0, 0.2)


def test_costs_of_the_two_rules():
    out = lines_for(0.2, 0.0)
    assert "$5.50 (" in out  # half the events researched: (10 + 1) / 2
    assert "$3.50 (" in out  # a quarter researched after a $1 check: 1/4 x 11 + 1/4 x 1 + 1/2 x 1
