"""Checks of the final test on made-up events whose answer is known. No data needed."""

from collections.abc import Callable
from pathlib import Path

import final_test
import numpy as np
import pytest
from explore import load_event, resamples
from final_test import CUT, LABELLERS, costs, disagreement, gap, main, majority, report, verdict
from made_up import question, row, rows

# MAYBE is above zero for about 80% of its draws, so only a 95% range turns it down.
SURELY, MAYBE, NEVER = (np.array([mid, *np.linspace(low, high, 1000)]) for mid, low, high in
                        ((0.2, 0.1, 0.3), (0.1, -0.08, 0.3), (-0.2, -0.3, -0.1)))  # fmt: skip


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
        events.append({"yes": yes, "group": str(i), "all": got, "half": [got, got], "usd": {"none": 1.0, "baseline": 10.0, "every": 2.5},
                       "checks": [got | {"apart": CUT * (2 if i % 4 == 0 else 0.5)}] * 4})  # fmt: skip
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
    # A quarter researched after a $0.50 check, and the rest pay $1 in all: 1/4 x 10.50 + 3/4 x 1.
    assert "$3.38 (" in out


def test_benefit_kept_can_pass_100_percent_when_research_hurt_some_events():
    line = next(x for x in lines_for(0.2, -0.1).splitlines() if x.startswith("  carries over"))
    assert 150 < float(line.split("market ")[1].split("%")[0]) < 250


def test_better_than_uncertainty_is_claimed_only_when_it_is():
    assert "Better than uncertainty: yes" in lines_for(0.2, 0.0)
    assert "Better than uncertainty: not shown" in lines_for(0.1, 0.1)


def test_costs_average_each_kind_of_forecast_and_add_up_the_check(study: Callable[..., Path]):
    saved = rows(lambda *_: 0.5, lambda *_: 1.0)
    for r in saved:
        r["usdTotal"] = (
            {"GPT-5.5": 0.6}.get(r["modelName"], 0.1) if r["retrieval"] == "none" else 2.0 + r["rolloutIndex"]
        )
    saved.append(row("GPT-5.5", "none", 0, 0.5, mode="sequential", usdTotal=99.0))
    study("open", {"1": ("yes", saved)})
    event = load_event(question("1"))
    assert event
    got = costs(event, "open")
    assert np.isclose(got["none"], 0.2) and np.isclose(got["baseline"], 3.5) and np.isclose(got["every"], 1.0)


def test_the_try_that_checks_disagreement_never_measures_the_benefit(study: Callable[..., Path], capsys):
    # On try 0 the models disagree and research helps. On the others they agree and it does nothing.
    lucky = rows(lambda i, t: i / 4 if t == 0 else 0.5, lambda i, t: 1.0 if t == 0 else 0.5)
    steady = rows(lambda *_: 0.5, lambda *_: 0.5)
    study("open", {"1": ("yes", lucky), "2": ("no", steady)})
    main("open")
    line = next(x for x in capsys.readouterr().out.splitlines() if "and models disagree" in x)
    assert "researched   0.2" in line and "market 0% " in line


def test_the_locked_half_is_used_once_and_only_with_every_label(study: Callable[..., Path]):
    helped = rows(lambda *_: 0.5, lambda *_: 1.0)
    folder = study("locked", {"1": ("yes", helped), "2": ("no", helped)})
    labels = final_test.LABELS["locked"]
    complete = labels.read_text()
    labels.write_text("\n".join(complete.splitlines()[:-1]))
    with pytest.raises(SystemExit, match="does not cover"):
        main("locked")
    assert not (folder / "result.txt").exists()
    labels.write_text(complete)
    main("locked")
    first = (folder / "result.txt").read_text()
    with pytest.raises(SystemExit, match="has been used"):
        main("locked")
    assert (folder / "result.txt").read_text() == first
