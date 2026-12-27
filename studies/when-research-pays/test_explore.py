"""Checks of the stage 4 measures on made-up events whose answer is known. No data needed."""

from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest
from download import split_events
from explore import earned, load_event, measure, others_on_topic, resamples, share, split_share, text
from made_up import question, row, rows
from reading_list import has_opinion

ONE = np.ones((1, 4))


def test_share_of_the_top_half_and_of_ties():
    value = np.array([4.0, 3.0, 2.0, 1.0])
    held, total = share(np.array([9.0, 8.0, 7.0, 6.0]), value, ONE)
    assert (held[0], total[0]) == (7.0, 10.0)
    held, _ = share(np.array([1.0, 1.0, 1.0, 0.0]), value, ONE)  # three tie for two places
    assert np.isclose(held[0], 9.0 * 2 / 3)
    held, _ = share(np.zeros(4), value, ONE)  # a signal that says nothing gets chance
    assert np.isclose(held[0], 5.0)


def test_weights_count_an_event_as_often_as_it_was_drawn():
    score, value = np.array([3.0, 2.0, 1.0]), np.array([5.0, 1.0, 1.0])
    drawn, _ = share(score, value, np.array([[2.0, 0.0, 2.0]]))
    written_out, _ = share(np.array([3.0, 3.0, 1.0, 1.0]), np.array([5.0, 5.0, 1.0, 1.0]), ONE)
    assert np.isclose(drawn[0], written_out[0])


def test_an_even_benefit_with_noisy_tries_gives_half():
    rng = np.random.default_rng(0)
    halves = [1 + rng.normal(0, 2, 20_000) for _ in range(2)]
    assert abs(split_share(halves, halves, np.ones((1, 20_000)))[0] - 0.5) < 0.02


def test_groups_are_drawn_whole():
    weights = resamples(["a", "a", "b", "c"], np.random.default_rng(0))
    assert (weights[0] == 1).all() and (weights[:, 0] == weights[:, 1]).all()


def test_topic_score_leaves_the_event_itself_out():
    assert others_on_topic(["x", "x", "y"], np.array([1.0, 3.0, 8.0])).tolist() == [3.0, 1.0, 2.0]


def made_up_cells(n: int, informed: bool, rng: np.random.Generator) -> list[list[dict]]:
    """Yes/no events. Research either learns the true chance, or moves the forecast at random."""
    events = []
    for _ in range(n):
        chance = rng.uniform(0.1, 0.9)
        happened, wandered = rng.random() < chance, rng.uniform(0.1, 0.9)
        target = chance if informed else wandered

        def tries(centre: float, noise: float) -> dict[int, np.ndarray]:
            ps = centre + rng.normal(0, noise, 4)
            return {t: np.array([p, 1 - p]) for t, p in enumerate(ps)}

        market, outcome = np.array([chance, 1 - chance]), np.array([float(happened), 1.0 - happened])
        cell = {"model": "m", "step": 0, "market": market, "outcome": outcome}
        # The two arms differ in noise, so leaving out either noise correction shows.
        events.append([cell | {"none": tries(0.5, 0.2), "baseline": tries(target, 0.05)}])
    return events


def test_moves_are_fully_earned_only_when_research_learns_something():
    rng = np.random.default_rng(1)
    for informed, expected in ((True, 1.0), (False, -1.0)):
        parts = [earned(cells) for cells in made_up_cells(20_000, informed, rng)]
        move, gain = (np.mean([p[k] for p in parts]) for k in ("move", "outcome"))
        assert abs(gain / move - expected) < 0.08


def test_benefit_is_positive_when_research_finds_the_market_price():
    cells = made_up_cells(1, True, np.random.default_rng(2))[0]
    cells[0]["none"] = {t: np.array([1.0, 0.0]) for t in range(4)}
    got = measure(cells, (0, 1))
    assert got["market"] > 0 and got["uncertainty"] == 0 and got["tries disagree"] == 0


def cell(model: str, plain: list[float], researched: list[float], step: int = 0) -> dict:
    """The market and the outcome both say 100% yes."""
    sure = np.array([1.0, 0.0])
    arms = {"none": plain, "baseline": researched}
    return {"model": model, "step": step, "market": sure, "outcome": sure,
            **{arm: {t: np.array([p, 1 - p]) for t, p in enumerate(ps)} for arm, ps in arms.items()}}  # fmt: skip


def test_measure_uses_only_the_tries_it_is_given():
    cells = [cell("a", [0.5, 0.5, 0.0, 0.0], [1.0, 1.0, 0.0, 0.0])]
    first, second = measure(cells, (0, 1)), measure(cells, (2, 3))
    assert np.isclose(first["market"], 0.5) and np.isclose(first["uncertainty"], 0.5)
    assert second["market"] == second["uncertainty"] == 0
    assert np.isclose(measure(cells, (0, 2))["tries disagree"], 2 * 0.5**2 / 2)


def test_models_disagree_by_their_distance_from_their_average():
    cells = [cell("a", [0.4] * 4, [0.5] * 4), cell("b", [0.6] * 4, [0.5] * 4), cell("a", [0.9] * 4, [0.5] * 4, step=1)]
    assert np.isclose(measure(cells, (0, 1))["models disagree"], 2 * 0.1**2 / 2)  # the date with one model counts as 0


def test_the_range_printed_is_95_percent():
    assert text(np.array([0.3, *np.linspace(0, 1, 1001)]), 1) == "30.0% (2.5 to 97.5)"


def test_loading_drops_what_the_plan_says_to_drop(study: Callable[..., Path]):
    saved = rows(lambda *_: 0.5, lambda *_: 1.0)
    saved += [row("GPT-5.5", "none", 0, 0.0, mode="sequential"),  # the arm with memory of earlier dates
              row("GPT-5.4", "none", 0, 0.0, forecast={"Maybe": 1.0}),  # an option the question lacks
              row("GPT-5.4", "none", 1, 0.0, parseOk=False), row("GLM-5", "none", 0, 0.0)]  # fmt: skip
    study("open", {"1": ("yes", saved)})
    event = load_event(question("1"))
    assert event and len(event["cells"]) == 5
    assert np.isclose(measure(event["cells"], (0, 1, 2, 3))["market"], 0.5)  # any of the four would change this


def test_a_model_needs_a_try_with_and_without_research_in_each_half(study: Callable[..., Path]):
    saved = [r for r in rows(lambda *_: 0.5, lambda *_: 1.0)
             if not (r["modelName"] == "GPT-5.5" and r["retrieval"] == "none" and r["rolloutIndex"] in (2, 3))]  # fmt: skip
    study("open", {"1": ("yes", saved)})
    event = load_event(question("1"))
    assert event and sorted(c["model"] for c in event["cells"]) == ["gpt54", "gpt56sol", "opus46", "opus48"]


def test_a_winner_the_market_did_not_list_counts_against_every_forecast(study: Callable[..., Path]):
    study("open", {"1": ("yes", rows(lambda *_: 0.5, lambda *_: 1.0))})
    event = load_event(question("1") | {"label": "Neither"})
    assert event and event["cells"][0]["outcome"].tolist() == [0.0, 0.0, 1.0]


def test_a_price_needs_an_opinion():
    assert has_opinion({"a": 0.34, "b": 0.33, "c": 0.33})  # three options may be even
    assert has_opinion({"a": 0.7, "b": 0.1, "c": 0.1, "d": 0.1})
    assert not has_opinion(dict.fromkeys("abcd", 0.25)) and not has_opinion(None) and not has_opinion({})


def test_events_are_split_by_their_last_forecast_date():
    dates = {"9": ["2026-01-01", "2026-04-01"], "2": ["2026-02-01"], "3": ["2026-03-01"], "1": ["2026-03-01"]}
    events = [{"event_id": i, "metadata": {"forecast_dates": d}} for i, d in dates.items()]
    assert split_events(events) == {"open": ["2", "1"], "locked": ["3", "9"]}


def test_nothing_here_can_reach_the_network():
    import urllib.request

    with pytest.raises(BaseException, match="(?i)network|egress|blocked"):
        urllib.request.urlopen("http://192.0.2.1", timeout=2)  # an address, so nothing is looked up
