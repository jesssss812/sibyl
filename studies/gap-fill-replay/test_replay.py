"""Checks on the parts of the replay that guard money and validity. No network, no cost.

Run: uv run pytest studies/gap-fill-replay
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import replay
from forecasting_tools.ai_models import general_llm
from litellm.exceptions import RateLimitError
from litellm.files.main import ModelResponse
from litellm.types.utils import Choices, Message, Usage

from sibyl.config.models import FORECASTER_LLMS
from sibyl.platform.funding import SPEND_LEDGER_ENV, configure_funding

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
        if self.error:
            raise self.error
        return ANSWER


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


async def test_every_call_is_made_once_and_a_second_run_repeats_none(tmp_path: Path) -> None:
    model, out = FakeModel(), tmp_path / "calls.jsonl"
    await replay.make_calls(prompt_rows(23), model, out)
    assert model.calls == 138
    await replay.make_calls(prompt_rows(23), model, out)
    assert model.calls == 138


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


@pytest.mark.parametrize("refused", [False, True])
def test_the_paid_run_uses_only_the_grant_key_and_no_web_access(
    refused: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[dict[str, Any]] = []

    async def fake_acompletion(**kwargs: Any) -> ModelResponse:
        sent.append(kwargs)
        if refused:
            raise RateLimitError("rate limited", llm_provider="openrouter", model=replay.MODEL)
        response = ModelResponse()
        response.choices = [Choices(message=Message(role="assistant", content=ANSWER), finish_reason="stop", index=0)]
        response.usage = Usage(prompt_tokens=1, completion_tokens=1, total_tokens=2)  # type: ignore[attr-defined]
        return response

    monkeypatch.setattr(general_llm, "acompletion", fake_acompletion)
    monkeypatch.setattr("sibyl.platform.funding.check_grant_key_cap", lambda key, limit: limit)
    monkeypatch.setattr("sibyl.platform.llm_retry.is_broadly_retryable", lambda exc: False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "personal")
    monkeypatch.setenv("SIBYL_EXPERIMENT_OPENROUTER_API_KEY", "grant")
    monkeypatch.setenv("OAI_ANTH_OPENROUTER_KEY", "metaculus")
    monkeypatch.setenv(SPEND_LEDGER_ENV, "")  # restored after the run points it at the study's ledger
    monkeypatch.setattr(replay, "PROMPTS", tmp_path / "prompts.jsonl")
    monkeypatch.setattr(replay, "CALLS", tmp_path / "calls.jsonl")
    monkeypatch.setattr(replay, "LEDGER", tmp_path / "spend.sqlite3")
    replay.PROMPTS.write_text("".join(json.dumps(row) + "\n" for row in prompt_rows(1)))
    try:
        replay.paid_run(max_usd=5)
    finally:
        configure_funding(None)

    assert len(sent) >= 5
    assert {call["api_key"] for call in sent} == {"grant"}
    assert {call["model"] for call in sent} == {replay.MODEL}
    assert not any(name in call for call in sent for name in ("tools", "plugins", "web_search_options", "extra_body"))
    assert replay.CALLS.exists() is not refused
    if not refused:
        assert len(replay.read_jsonl(replay.CALLS)) == len(sent) == 6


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
