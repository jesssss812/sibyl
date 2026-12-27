"""The guards that tests/ has and this folder would otherwise lack, and a folder of made-up study files."""

import json
from collections.abc import Callable
from pathlib import Path

import explore
import final_test
import pytest
import reproduce
from made_up import question

from tests.conftest import _block_network_egress, _isolate_spend_ledger

__all__ = ["_block_network_egress", "_isolate_spend_ledger"]


@pytest.fixture
def study(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[..., Path]:
    """Writes made-up events and points every script at them. Each market says 100% yes, and yes happens."""
    for module in (reproduce, explore, final_test):
        monkeypatch.setattr(module, "DATA", tmp_path)
    monkeypatch.setattr(final_test, "LABELS", {h: tmp_path / f"labels_{h}.csv" for h in ("open", "locked")})
    monkeypatch.setattr(final_test, "RESULT", tmp_path / "result.txt")

    def write(half: str, events: dict[str, tuple[str, list[dict]]]) -> Path:
        (tmp_path / half).mkdir(exist_ok=True)
        questions, labels = [], ["event_id,group,opus_5_6,opus_5_5,sonnet_5_6"]
        for name, (label, saved) in events.items():
            (tmp_path / half / f"{name}.json").write_text(json.dumps(saved))
            questions.append(json.dumps(question(name)))
            labels.append(f"{name},{name},{label},{label},{label}")
        (tmp_path / "questions.jsonl").write_text("\n".join(questions))
        (tmp_path / "split.json").write_text(json.dumps({half: list(events)}))
        final_test.LABELS[half].write_text("\n".join(labels))
        return tmp_path

    return write
