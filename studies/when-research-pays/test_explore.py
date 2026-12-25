"""Checks of the stage 4 measures on made-up events whose answer is known. No data needed."""

import numpy as np
from explore import earned, measure, others_on_topic, resamples, share, split_share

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

        def tries(centre: float) -> dict[int, np.ndarray]:
            ps = centre + rng.normal(0, 0.05, 4)
            return {t: np.array([p, 1 - p]) for t, p in enumerate(ps)}

        market, outcome = np.array([chance, 1 - chance]), np.array([float(happened), 1.0 - happened])
        cell = {"model": "m", "step": 0, "market": market, "outcome": outcome}
        events.append([cell | {"none": tries(0.5), "baseline": tries(target)}])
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
