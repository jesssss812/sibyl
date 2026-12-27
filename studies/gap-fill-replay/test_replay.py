"""Checks on the parts of the replay that guard money and validity. No network, no cost.

Run: uv run pytest studies/gap-fill-replay
"""

from __future__ import annotations

import asyncio
import json
import socket
import sqlite3
from decimal import Decimal
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import numpy as np
import pytest
import replay
from forecasting_tools.ai_models import general_llm
from litellm.exceptions import RateLimitError
from litellm.files.main import ModelResponse
from litellm.types.utils import Choices, Message, Usage

from sibyl.config.models import FORECASTER_LLMS
from sibyl.config.settings import MODEL_TIER_ENV
from sibyl.platform.experiment_funding import SpendLedger

ANSWER = '```json\n{"question_type": "binary", "posterior_prob": 0.2}\n```'
BRIEFING = "## News\n\nfacts" + replay.GAP_FILL_START + "### Gap 1\n\nmore facts"


def prompt_rows(n_questions: int) -> list[dict[str, Any]]:
    return [
        {"question_id": q, "version": v, "prompt": f"{q} {v}", "input_tokens": 20_000, "october_sonnet": 0.2}
        for q in range(n_questions)
        for v in replay.VERSIONS
    ]


class FakeModel:
    def __init__(self, error: Exception | None = None) -> None:
        self.calls = 0
        self.error = error

    async def invoke(self, prompt: str) -> str:
        self.calls += 1
        await asyncio.sleep(0)
        if self.error:
            raise self.error
        return ANSWER


def test_the_suites_network_guard_covers_these_tests() -> None:
    with pytest.raises(RuntimeError, match="Network access blocked"):
        socket.create_connection(("203.0.113.1", 80), timeout=0.1)


def test_only_the_gap_fill_section_is_removed() -> None:
    assert replay.split_off_gap_fill(BRIEFING) == "## News\n\nfacts"
    for unexpected in ("## News", BRIEFING + BRIEFING, BRIEFING + "\n\n" + replay.GAP_FILL_V2_HEADING):
        with pytest.raises(ValueError):
            replay.split_off_gap_fill(unexpected)


def test_a_prompt_that_differs_elsewhere_is_rejected() -> None:
    complete = f"intro\nfacts\n{replay.GAP_FILL_HEADING}\nmore\ntoday"
    replay.check_only_gap_fill_removed(complete, "intro\nfacts\ntoday")
    with pytest.raises(ValueError):
        replay.check_only_gap_fill_removed(complete, "intro\nfacts\ntomorrow")
    with pytest.raises(ValueError):
        replay.check_only_gap_fill_removed(complete + "\nsee gap-fill", "intro\nfacts\ntoday\nsee gap-fill")
    with pytest.raises(ValueError):  # one block taken out, but not the gap-fill section
        replay.check_only_gap_fill_removed("intro\nfacts\ntoday", "intro\ntoday")


async def test_every_call_is_made_once_and_a_second_run_repeats_none(tmp_path: Path) -> None:
    model, out = FakeModel(), tmp_path / "calls.jsonl"
    await replay.make_calls(prompt_rows(23), model, out)
    assert model.calls == 138
    await replay.make_calls(prompt_rows(23), model, out)
    assert model.calls == 138


async def test_a_saved_answer_that_cannot_be_read_is_not_asked_for_again(tmp_path: Path) -> None:
    model, out = FakeModel(), tmp_path / "calls.jsonl"
    await replay.make_calls(prompt_rows(1), model, out, read=lambda answer: None)
    await replay.make_calls(prompt_rows(1), model, out)
    assert model.calls == 6


async def test_calls_in_flight_count_towards_the_budget(tmp_path: Path) -> None:
    model = FakeModel()  # each call is allowed $0.166, and none is charged until it returns
    await replay.make_calls(prompt_rows(23), model, tmp_path / "calls.jsonl", spent_usd=lambda: 0.0, max_usd=0.4)
    assert model.calls == 2


async def test_the_budget_stops_new_calls(tmp_path: Path) -> None:
    model = FakeModel()
    await replay.make_calls(
        prompt_rows(23), model, tmp_path / "calls.jsonl", spent_usd=lambda: 0.07 * model.calls, max_usd=1.0
    )
    assert 0 < 0.07 * model.calls <= 1.0


async def test_repeated_failures_stop_the_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sibyl.platform.llm_retry.is_broadly_retryable", lambda exc: False)
    model = FakeModel(error=RuntimeError("provider down"))
    await replay.make_calls(prompt_rows(23), model, tmp_path / "calls.jsonl")
    assert model.calls <= 5 + 4  # five failures, plus calls already in flight


@pytest.fixture
def paid_setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """A paid run ready to start against a fake provider. Returns the requests it receives."""
    sent: list[dict[str, Any]] = []

    async def fake_acompletion(**kwargs: Any) -> ModelResponse:
        sent.append(kwargs)
        response = ModelResponse()
        response.choices = [Choices(message=Message(role="assistant", content=ANSWER), finish_reason="stop", index=0)]
        response.usage = Usage(prompt_tokens=1, completion_tokens=1, total_tokens=2)  # type: ignore[attr-defined]
        return response

    monkeypatch.setattr(general_llm, "acompletion", fake_acompletion)
    monkeypatch.setattr("sibyl.platform.funding.check_grant_key_cap", lambda key, limit: limit)
    monkeypatch.setattr("sibyl.platform.llm_retry.is_broadly_retryable", lambda exc: False)
    monkeypatch.setenv(MODEL_TIER_ENV, "prod")
    monkeypatch.setenv("OPENROUTER_API_KEY", "personal")
    monkeypatch.setenv("SIBYL_EXPERIMENT_OPENROUTER_API_KEY", "grant")
    monkeypatch.setenv("OAI_ANTH_OPENROUTER_KEY", "metaculus")
    monkeypatch.setattr(replay, "PROMPTS", tmp_path / "prompts.jsonl")
    monkeypatch.setattr(replay, "CALLS", tmp_path / "calls.jsonl")
    monkeypatch.setattr(replay, "LEDGER", tmp_path / "spend.sqlite3")
    replay.PROMPTS.write_text("".join(json.dumps(row) + "\n" for row in prompt_rows(1)))
    return sent


@pytest.mark.parametrize("refused", [False, True])
def test_the_paid_run_uses_only_the_grant_key_and_no_web_access(
    refused: bool, paid_setup: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    sent = paid_setup
    if refused:

        async def refuse(**kwargs: Any) -> ModelResponse:
            sent.append(kwargs)
            raise RateLimitError("rate limited", llm_provider="openrouter", model=replay.MODEL)

        monkeypatch.setattr(general_llm, "acompletion", refuse)
    replay.paid_run(max_usd=5)

    assert len(sent) >= 5
    assert {call["api_key"] for call in sent} == {"grant"}
    assert {call["model"] for call in sent} == {replay.MODEL}
    assert not any(name in call for call in sent for name in ("tools", "plugins", "web_search_options", "extra_body"))
    assert replay.CALLS.exists() is not refused
    if not refused:
        assert len(replay.read_jsonl(replay.CALLS)) == len(sent) == 6
    with sqlite3.connect(replay.LEDGER) as db:
        assert db.execute("SELECT limit_usd FROM runs").fetchall() == [("5",)]


@pytest.mark.parametrize("tier", ["", "free"])
def test_the_paid_run_must_be_asked_for(
    tier: str, paid_setup: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(MODEL_TIER_ENV, tier)
    with pytest.raises(SystemExit, match="spends money"):
        replay.paid_run(max_usd=5)
    assert not paid_setup
    assert not replay.LEDGER.exists()


def hold_a_dollar() -> None:
    """Four calls sent by a run that was then killed, so their charges are unknown and $0.25 each is held."""
    ledger = SpendLedger(replay.LEDGER)
    ledger.start_run("stopped", Decimal(5))
    for n in range(4):
        ledger.reserve(f"call-{n}", "stopped", replay.MODEL, "forecaster", replay.GRANT_HOLD_PER_CALL_USD)


def test_money_an_earlier_run_still_holds_counts_towards_the_limit(
    paid_setup: list[dict[str, Any]], capsys: pytest.CaptureFixture[str]
) -> None:
    hold_a_dollar()
    with pytest.raises(SystemExit, match="still hold \\$1.00"):
        replay.paid_run(max_usd=1.2)
    assert not paid_setup
    replay.paid_run(max_usd=1.3)
    assert len(paid_setup) == 1
    assert "STOPPED EARLY: the next call could pass the $1.3 limit" in capsys.readouterr().out


def test_retries_after_a_restart_stay_within_the_limit(
    paid_setup: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fail(**kwargs: Any) -> ModelResponse:
        paid_setup.append(kwargs)
        raise RuntimeError("no answer")

    monkeypatch.setattr(general_llm, "acompletion", fail)
    monkeypatch.setattr("sibyl.platform.llm_retry.is_broadly_retryable", lambda exc: "no answer" in str(exc))
    monkeypatch.setattr("sibyl.platform.llm_retry.asyncio.sleep", AsyncMock())  # no wait between retries
    hold_a_dollar()
    replay.paid_run(max_usd=1.6)  # room to hold two more requests, and each call would like four
    assert len(paid_setup) == 2


def test_the_model_settings_are_octobers() -> None:
    [october] = [llm for llm in FORECASTER_LLMS if llm.model == replay.MODEL]
    ours = replay.october_sonnet("any")

    def settings(kwargs: dict[str, Any]) -> dict[str, Any]:
        return {name: value for name, value in kwargs.items() if name != "api_key"}

    assert settings(ours.litellm_kwargs) == settings(october.litellm_kwargs)


def test_a_question_with_an_unreadable_answer_is_left_out() -> None:
    calls = [
        {"question_id": q, "version": v, "repeat": r, "probability": 0.3}
        for q in (1, 2)
        for v in replay.VERSIONS
        for r in range(1, replay.REPEATS + 1)
    ]
    calls[0]["probability"] = None
    ids, table = replay.forecast_table(calls)
    assert ids == [2]
    assert table.shape == (1, 2, replay.REPEATS)


@pytest.mark.parametrize(("shift", "expected"), [(0.0, "TOO SMALL TO MATTER"), (0.10, "MOVED BEYOND CHANCE")])
def test_the_verdict_on_known_shifts(shift: float, expected: str) -> None:
    rng = np.random.default_rng(1)
    centre = np.full((23, 2, 1), 0.4)
    centre[:, 1] += shift
    assert replay.verdict(replay.summarize(rng.normal(centre, 0.02, (23, 2, 3)), draws=1_000)) == expected


@pytest.mark.parametrize(
    ("low", "high", "p", "expected"),
    [
        (0.0, 0.029, 0.001, "TOO SMALL TO MATTER"),
        (0.0, 0.05, 0.04, "MOVED BEYOND CHANCE"),
        (0.0, 0.05, 0.06, "UNDECIDED"),
    ],
)
def test_the_verdict_rules(low: float, high: float, p: float, expected: str) -> None:
    result = {"typical_true_shift_low": low, "typical_true_shift_high": high, "p_value": p}
    assert replay.verdict(result) == expected


def test_noise_is_not_reported_as_a_shift() -> None:
    table = np.random.default_rng(1).normal(0.5, 0.06, (2_000, 2, 3))
    assert replay.summarize(table, draws=100)["typical_true_shift"] < 0.015  # 0.049 if noise were left in


def test_the_size_and_its_range_on_a_known_table() -> None:
    table = np.full((100, 2, 3), 0.5)
    table[:50, 1] += 0.1
    result = replay.summarize(table)
    # The mean squared shift is 0.005 with a standard error of 0.0005.
    assert result["typical_true_shift"] == pytest.approx(0.005**0.5)
    assert result["typical_true_shift_low"] == pytest.approx((0.005 - 1.96 * 0.0005) ** 0.5, abs=0.002)
    assert result["typical_true_shift_high"] == pytest.approx((0.005 + 1.96 * 0.0005) ** 0.5, abs=0.002)


def test_no_verdict_when_two_questions_are_incomplete() -> None:
    prompts = [{**row, "question": "?"} for row in prompt_rows(replay.N_QUESTIONS)]
    calls = [
        {"question_id": row["question_id"], "version": row["version"], "repeat": r, "probability": 0.3}
        for row in prompts
        for r in range(1, replay.REPEATS + 1)
    ]
    calls[0]["probability"] = None
    replay.analyze(calls, prompts)
    calls[-1]["probability"] = None
    with pytest.raises(SystemExit):
        replay.analyze(calls, prompts)
