"""Checks of the later numbers on made-up events whose answer is known. No data needed."""

from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest
from afterwards import averaged, chance_of_passing, changed, describe, load, match_final_test, ways_to_spend
from explore import measure
from final_test import CUT, TRIES, main
from made_up import rows


def event(yes: bool, benefit: float, apart: float, averaged_benefit: float = 0.0, group: str = "g") -> dict:
    got = {"market": benefit, "outcome": benefit}
    got |= {f"{k} averaged": averaged_benefit for k in ("market", "outcome")}
    return {"yes": yes, "group": group, "checks": [got | {"apart": apart}] * 4, "all": got,
            "usd": {"none": 3.0, "baseline": 11.0, "every": 10.0}}  # fmt: skip


def test_each_way_of_spending_on_four_events():
    # The rule picks events 1 and 2. The models disagree on 1 and 3.
    events = [
        event(True, 5, 2 * CUT, 1),
        event(True, 1, CUT / 2, 1),
        event(False, 3, 2 * CUT, 1),
        event(False, -1, CUT / 2, 1),
    ]
    ways = ways_to_spend(events, np.ones((1, 4)))
    got = {name: {k: float(v[0]) for k, v in way.items()} for name, way in ways.items()}
    assert (got["never"]["cost"], got["always"]["cost"]) == (3, 11)
    assert (got["rule"]["cost"], got["rule"]["random"], got["rule"]["market"]) == (7, 0.5, 6 / 8)
    # Shared, the check costs $2. Half then pay $11, and half pay the $1 left of a plain forecast.
    assert (got["disagree"]["cost"], got["disagree"]["random"], got["disagree"]["market"]) == (8, 5 / 8, 8 / 8)
    assert got["disagree"]["outcome beyond random"] == 3 / 8
    # A single forecast pays for the whole $10 check, which already includes a plain forecast.
    assert got["disagree, one forecast"]["cost"] == 10 + 11 / 2
    assert (got["disagree, averaged"]["cost"], got["disagree, averaged"]["market"]) == (8, 0.5)


def cell(model: str, step: int, plain: float, researched: float, market: float) -> dict:
    """Yes happens, whatever the market said."""
    arms = {arm: {t: np.array([p, 1 - p]) for t in TRIES} for arm, p in (("none", plain), ("baseline", researched))}
    return {
        "model": model,
        "step": step,
        "market": np.array([market, 1 - market]),
        "outcome": np.array([1.0, 0.0]),
        **arms,
    }


def test_averaging_the_models_first_takes_their_spread_out_of_the_benefit():
    cells = [cell("a", 0, 0.3, 0.5, 0.5), cell("b", 0, 0.7, 0.5, 0.5)]  # they average 0.5, just what research gives
    alone = measure(cells, TRIES)
    assert np.isclose(alone["market"], alone["models disagree"]) and alone["market"] > 0
    assert np.isclose(averaged(cells, TRIES)["market averaged"], 0)


def test_averaging_keeps_dates_and_measures_apart():
    # The first date gains nothing. On the second the average goes from 0.3 to 0.8, with the market at 0.8.
    cells = [
        cell("a", 0, 0.3, 0.5, 0.5),
        cell("b", 0, 0.7, 0.5, 0.5),
        cell("a", 1, 0.2, 0.9, 0.8),
        cell("b", 1, 0.4, 0.7, 0.8),
    ]
    got = averaged(cells, TRIES)
    assert np.isclose(got["market averaged"], (0 + 2 * 0.5**2) / 2)
    assert np.isclose(got["outcome averaged"], (0 + 2 * 0.7**2 - 2 * 0.2**2) / 2)


def test_later_numbers_need_the_events_that_were_tested(study: Callable[..., Path], monkeypatch: pytest.MonkeyPatch):
    helped, not_helped = rows(lambda *_: 0.5, lambda *_: 1.0), rows(lambda *_: 0.5, lambda *_: 0.6)
    folder = study("locked", {"1": ("yes", helped), "2": ("no", not_helped)})
    main("locked")
    _, ways = match_final_test(load("locked"))
    assert np.isclose(ways["rule"]["market"][0], 0.5 / (0.5 + 0.5 - 0.32))
    with monkeypatch.context() as patch, pytest.raises(SystemExit, match="do not reproduce"):
        patch.setattr(
            "afterwards.ways_to_spend", lambda *_: ways | {"rule": ways["always"] | ways["never"] | ways["disagree"]}
        )
        match_final_test(load("locked"))
    study("locked", {"1": ("yes", helped), "2": ("no", helped)})
    assert (folder / "result.txt").exists()
    with pytest.raises(SystemExit, match="do not reproduce"):
        match_final_test(load("locked"))


def test_a_check_and_its_benefit_never_share_a_try(study: Callable[..., Path]):
    # On try 0 the models disagree and research helps. On the others they agree and it does nothing.
    lucky = rows(lambda i, t: i / 4 if t == 0 else 0.5, lambda i, t: 1.0 if t == 0 else 0.5)
    study("open", {"1": ("yes", lucky)})
    first, *others = load("open")[0]["checks"]
    assert first["apart"] > CUT and first["market"] == first["market averaged"] == 0
    assert all(c["apart"] == 0 and c["market"] > 0 and c["market averaged"] > 0 for c in others)


def test_the_ten_events_jess_read_have_no_first_label(study: Callable[..., Path], monkeypatch: pytest.MonkeyPatch):
    helped = rows(lambda *_: 0.5, lambda *_: 1.0)
    folder = study("open", {"1": ("yes", helped), "2": ("no", helped), "3": ("no", helped)})
    (folder / "first.csv").write_text("event_id,carries_over,group\n1,yes,a\n2,no,b\n3,,c\n")
    monkeypatch.setattr("afterwards.FIRST_LABELS", folder / "first.csv")
    assert [e["yes"] for e in load("open", first=True)] == [True, False, None]
    assert [e["yes"] for e in load("open")] == [True, False, False]


def test_the_chance_of_passing_needs_both_measures_and_allows_for_an_unlucky_sample():
    def events(gain: dict[str, float]) -> list[dict]:
        """Benefit sits 0.5 above or below its group's average, so the gap's standard error is about 0.13."""
        return [{"yes": i % 2 == 0, "group": str(i),
                 "all": {k: g * (i % 2 == 0) + (0.5 if i % 4 < 2 else -0.5) for k, g in gain.items()}} for i in range(60)]  # fmt: skip

    def chance(market: float, outcome: float) -> float:
        return chance_of_passing(events({"market": market, "outcome": outcome}), np.random.default_rng(0), 200, 400)

    assert chance(2, 2) == 1
    assert chance(2, 0) < 0.1 and chance(0, 2) < 0.1
    # A gap 2.3 standard errors above zero passes here, but a new sample would often miss.
    assert 0.45 < chance(0.3, 0.3) < 0.8


def test_each_change_to_the_final_test_changes_one_thing():
    locked = [
        {"id": i, "group": g, "yes": True} for i, g in (("375204", "a"), ("301324", "b"), ("3", "bulgaria election"))
    ]
    ruled, unshared, no_vote = changed(locked, [{"group": "b"}]).values()
    assert [e["yes"] for e in ruled] == [False, False, True]
    assert [e["id"] for e in unshared] == ["375204", "3"] and [e["id"] for e in no_vote] == ["375204", "301324"]


def test_the_description_counts_the_top_tenth_and_the_hurt(study: Callable[..., Path], capsys: pytest.CaptureFixture):
    def saved(researched: float) -> list[dict]:
        return rows(lambda *_: 0.5, lambda *_: researched)

    # Benefits are 0.5 once, 0.18 eight times and -0.22 once.
    events = {"0": ("yes", saved(1.0)), "1": ("no", saved(0.4))} | {str(i): ("no", saved(0.6)) for i in range(2, 10)}
    study("open", events)
    describe(load("open"))
    out = capsys.readouterr().out
    assert f"top tenth holds {0.5 / (0.5 + 8 * 0.18 - 0.22):.0%} (" in out
    assert out.count("1 of 10") == 2
    assert f"average benefit yes 0.500, no {(8 * 0.18 - 0.22) / 9:.3f}" in out
