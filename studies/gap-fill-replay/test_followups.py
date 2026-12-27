"""Checks on the two follow-up tests. No network, no cost."""

from __future__ import annotations

import json
from typing import Any

import fixed_page
import numbers_replay as numbers
import numpy as np
import pytest
import replay

PERCENTILES = (0.01, 0.025, 0.05, 0.1, 0.2, 0.4, 0.5, 0.6, 0.8, 0.9, 0.95, 0.975, 0.99)


def answer(values: list[float]) -> str:
    return f"text\n```json\n{json.dumps({'question_type': 'numeric', 'declared_percentiles': dict(zip(PERCENTILES, values))})}\n```"


def test_percentiles_are_read_with_repeats_but_not_out_of_order() -> None:
    values = [22.0] * 5 + [23.0] * 4 + [24.0, 24.0, 25.0, 25.6]
    read = numbers.read_percentiles(answer(values))
    assert read is not None and list(read.values()) == values
    assert numbers.read_percentiles(answer([23.0, *values[1:]])) is None
    assert numbers.read_percentiles(answer(values[:-1])) is None
    assert numbers.read_percentiles("no forecast") is None


def test_one_cutoff_gives_the_yes_no_measurements() -> None:
    # A yes/no forecast is a curve with a single cutoff that matters, so both tests must agree.
    table = np.random.default_rng(1).uniform(0.2, 0.8, (23, 2, 3))
    curves = np.stack([np.zeros_like(table), table, np.ones_like(table)], axis=-1)
    compared = [numbers.compare(c) for c in curves]
    # The middle cutoff carries half the weight; the certain ones at each end carry the rest.
    ours, yes_no = numbers.summarize(compared), replay.summarize(table)
    assert 2 * ours["typical_true_shift"] ** 2 == pytest.approx(yes_no["typical_true_shift"] ** 2)
    assert ours["observed_gap"] * 2**0.5 == pytest.approx(yes_no["observed_gap"])
    assert ours["p_value"] == pytest.approx(yes_no["p_value"], abs=0.03)


def test_the_displayed_range_does_not_change_the_gap() -> None:
    inside = np.sort(np.random.default_rng(2).uniform(size=(2, 3, 9)), axis=-1)
    padded = np.concatenate([np.zeros((2, 3, 50)), inside, np.ones((2, 3, 50))], axis=-1)
    wider = np.concatenate([np.zeros((2, 3, 500)), inside, np.ones((2, 3, 500))], axis=-1)
    assert numbers.compare(padded)["gap"] == pytest.approx(numbers.compare(wider)["gap"])


QUESTION: dict[str, Any] = {
    "question_type": "numeric", "question_text": "How many?", "lower_bound": 0.0, "upper_bound": 100.0,
    "open_lower_bound": False, "open_upper_bound": True, "cdf_size": 201, "zero_point": None,
}  # fmt: skip


def test_an_answer_sibyl_would_refuse_drops_the_question() -> None:
    good = dict(zip((f"{p:g}" for p in PERCENTILES), np.linspace(10, 60, 13)))
    bad = dict(zip(good, np.linspace(-40, 60, 13)))
    calls = [
        {"question_id": q, "version": v, "repeat": n, numbers.FIELD: bad if (q, v, n) == (2, replay.WITHOUT, 2) else good}
        for q in (1, 2) for v in replay.VERSIONS for n in (1, 2)
    ]  # fmt: skip
    assert list(numbers.forecast_curves(calls, {"1": QUESTION, "2": QUESTION})) == [1]


def test_the_largest_questions_share_is_reported(capsys: pytest.CaptureFixture[str]) -> None:
    def stated(low: float) -> dict[str, float]:
        return dict(zip((f"{p:g}" for p in PERCENTILES), np.linspace(low, low + 40, 13)))

    ids = [*range(numbers.N_QUESTIONS - 1), min(numbers.MARKET_PRICES)]
    prompts = [
        {"question_id": q, "question": "How many?", "october_sonnet": stated(10), "source_page_unread": q % 2 == 0}
        for q in ids
    ]
    calls = [  # only the first three questions move
        {"question_id": q, "version": v, "repeat": n, numbers.FIELD: stated(30 if q < 3 and v == replay.WITHOUT else 10)}
        for q in ids for v in replay.VERSIONS for n in (1, 2)
    ]  # fmt: skip
    numbers.analyze(calls, prompts, {str(q): QUESTION for q in ids})
    assert "The 3 largest questions hold 100% of the squared shift" in capsys.readouterr().out


def test_only_the_unread_page_note_is_replaced() -> None:
    other = "### https://climatlas.com/tropical/\n(fetched 2026-10-19)\n\nother page"
    caveat = "Snapshot of the cited resolution source(s) as of 2026-10-19 — primary grading evidence."
    prompt = f"before\n\n{fixed_page.SNAPSHOT_HEADING}{caveat}\n\n{other}{fixed_page.UNREAD_NOTE}\n\nafter"
    page = f"### {fixed_page.PAGE}\n(fetched 2026-10-19)\n\npage text"
    expected = f"before\n\n{fixed_page.SNAPSHOT_HEADING}{caveat}\n\n{page}\n\n{other}\n\nafter"
    assert fixed_page.with_page(prompt, "page text") == expected


def test_nothing_after_the_forecast_leaks_into_the_page() -> None:
    for text in fixed_page.PAGES.values():
        for later in ("VANCE", "OLANA", "PENA", "December", "13.3"):
            assert later not in text


def test_each_page_gets_its_warning_above_its_text() -> None:
    sections = [f"### {url}\n(fetched 2026-10-19)\n\ntext of {url}" for url in fixed_page.MISSING_DATA]
    warned = fixed_page.with_warnings("\n\n".join(["before", *sections]))
    for url, missing in fixed_page.MISSING_DATA.items():
        assert f"(fetched 2026-10-19)\n\n{fixed_page.WARNING.format(missing=missing)}\n\ntext of {url}" in warned
    with pytest.raises(ValueError, match="expected one section"):
        fixed_page.with_warnings("no pages")
