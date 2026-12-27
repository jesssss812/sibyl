"""Checks of the comparison with the paper's table on made-up forecasts. No data needed."""

from collections.abc import Callable
from pathlib import Path

import pytest
import reproduce
from made_up import row, rows


def test_the_paper_check_compares_each_setting_and_reads_only_the_two_halves(
    study: Callable[..., Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
):
    # Yes happens, so a forecast of p scores 2 x (1 - p) squared.
    saved = rows(lambda *_: 0.5, lambda *_: 0.8) + [row("GPT-5.5", "baseline", 0, 0.9, mode="sequential")]
    scored = [r | {"brier": 2 * (1 - r["forecast"]["Yes"]) ** 2, "resolvedLabel": "Yes"} for r in saved]
    scored[0]["brier"] = 0.4  # a stored score that is wrong, on another model
    folder = study("open", {"1": ("yes", scored)})
    (folder / "reading").mkdir()
    (folder / "reading" / "guesses.json").write_text('{"note": "not a forecast file"}')
    monkeypatch.setattr(reproduce, "PAPER", {"GPT-5.5": (0.5, 0.08, 0.02)})
    reproduce.main()
    out = capsys.readouterr().out
    assert "largest gap to the paper's table: 0.0000; rows whose stored score differs from mine: 1" in out
