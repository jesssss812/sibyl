"""The same test as replay.py, on October's 30 questions that ask for a number.

README.md, "Follow-up: number questions", holds the measure and the rules. Commands:

    prepare   rebuild the 30 October prompts, with and without the gap-fill section (free)
    dry-run   push all 120 prompts through a fake model with the network blocked (free)
    power     simulate what the design can and cannot detect (free)
    run       make the real calls (PAID: needs the operator's go for this specific run)
    analyze   apply the analysis rules to the saved answers (free)
"""

from __future__ import annotations

import argparse
import asyncio
import itertools
import json
import logging
import random
import sys
from pathlib import Path
from typing import Any

import numpy as np
import replay
from forecasting_tools import NumericQuestion
from forecasting_tools.data_models.numeric_report import Percentile
from forecasting_tools.data_models.questions import DiscreteQuestion
from scipy.stats import norm

from sibyl.common.forecast_context import forecast_times
from sibyl.eval.ablation.offline_replay import no_network
from sibyl.forecasting.numeric.percentile_set import STANDARD_PERCENTILES
from sibyl.forecasting.numeric.pipeline import build_numeric_distribution, sanitize_percentiles
from sibyl.forecasting.numeric.utils import bound_messages
from sibyl.forecasting.prompts import numeric_prompt
from sibyl.forecasting.structured_output_schema import extract_json_block

FOLDER = replay.RESULTS / "numbers"  # gitignored
PROMPTS = FOLDER / "prompts.jsonl"
QUESTIONS = FOLDER / "questions.json"
CALLS = FOLDER / "calls.jsonl"
LEDGER = FOLDER / "spend.sqlite3"
FIELD = "percentiles"
N_QUESTIONS = 30
REPEATS = 2  # kept to two for cost
TOP = 3  # fixed before any results: how much of the shift the three largest questions hold
# Chosen AFTER the results, so these describe them and test nothing: questions on a market price.
MARKET_PRICES = {46355, 46356, 46368, 46374, 46383, 46405, 46407}
SNAPSHOT_HEADING = "## Resolution Source Snapshot"
UNREAD_PAGE = "could not be fetched"  # sibyl's note when a page the question cites would not open


# --- prepare --------------------------------------------------------------------------


def prepare(backtests: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    import tiktoken

    encoder = tiktoken.get_encoding("o200k_base")
    briefings, sonnet_answers = replay.logged_briefings(backtests)
    archive = replay.archived_briefings(backtests.parent / "research_outputs")
    ledger = replay.october_calls(backtests)
    rows: list[dict[str, Any]] = []
    questions: dict[str, Any] = {}
    token_offsets: set[int] = set()

    for path in sorted((backtests / "minibench_runs").glob("minibench-2026-10-*/forecasts/*.json")):
        for report in json.loads(path.read_text()):
            if report["question"]["question_type"] not in ("numeric", "discrete"):
                continue
            question = load_question(report["question"])
            qid = question.id_of_question
            assert qid is not None and question.page_url is not None
            briefing = briefings[question.page_url]
            if qid in archive and archive[qid].strip() != briefing.strip():
                raise ValueError(f"question {qid}: the log and the archive disagree about the briefing")
            shortened = replay.split_off_gap_fill(briefing)
            october = read_percentiles(sonnet_answers[qid])
            if october is None:
                raise ValueError(f"question {qid}: Sonnet's October forecast cannot be read from the log")

            billed_in, _, called_at = ledger[qid, replay.MODEL]
            upper, lower = bound_messages(question)
            with forecast_times({qid: called_at}):
                prompts = {
                    replay.COMPLETE: numeric_prompt(question, briefing, lower, upper),
                    replay.WITHOUT: numeric_prompt(question, shortened, lower, upper),
                }
            replay.check_only_gap_fill_removed(prompts[replay.COMPLETE], prompts[replay.WITHOUT])
            sol_tokens = len(encoder.encode(prompts[replay.COMPLETE], disallowed_special=()))
            token_offsets.add(ledger[qid, "openrouter/openai/gpt-6-sol"][0] - sol_tokens)

            questions[str(qid)] = {**report["question"], "api_json": {}}
            for version, prompt in prompts.items():
                rows.append(
                    {
                        "question_id": qid,
                        "question": question.question_text,
                        "version": version,
                        "october_sonnet": october,
                        "source_page_unread": UNREAD_PAGE in shortened.partition(SNAPSHOT_HEADING)[2],
                        "input_tokens": round(billed_in * len(prompt) / len(prompts[replay.COMPLETE])),
                        "prompt": prompt,
                    }
                )

    if len(rows) != N_QUESTIONS * 2:
        raise ValueError(f"expected {N_QUESTIONS} questions, built {len(rows) / 2:g}")
    if len(token_offsets) != 1:
        raise ValueError(f"rebuilt prompts do not match October's billed tokens: offsets {sorted(token_offsets)}")
    print(f"Rebuilt {len(rows)} prompts. Token counts match October's bill (fixed offset {token_offsets.pop()}).")
    return rows, questions


def load_question(saved: dict[str, Any]) -> NumericQuestion:
    kind = DiscreteQuestion if saved["question_type"] == "discrete" else NumericQuestion
    return kind.model_validate(saved)


# --- from an answer to a forecast -----------------------------------------------------


def read_percentiles(answer: str) -> dict[str, float] | None:
    """The answer's stated percentiles, or None if any that sibyl needs is missing or out of order.

    Repeated values are fine: whole-number questions produce them. sibyl's strict parser
    rejects those and pays a model to copy out the same numbers; reading them here is free.
    """
    try:
        stated = json.loads(extract_json_block(answer) or "")["declared_percentiles"]
        found = {f"{float(p):g}": float(v) for p, v in stated.items()}
        values = [found[f"{p:g}"] for p in STANDARD_PERCENTILES]
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    if values != sorted(values) or values[0] == values[-1]:
        return None
    return {f"{p:g}": v for p, v in zip(STANDARD_PERCENTILES, values)}


def chance_below(question: NumericQuestion, stated: dict[str, float]) -> np.ndarray:
    """sibyl's own forecast curve: the chance of landing below each of the question's cutoffs."""
    percentiles = [Percentile(percentile=float(p), value=v) for p, v in stated.items()]
    adjusted, zero_point = sanitize_percentiles(percentiles, question)
    curve = build_numeric_distribution(adjusted, question, zero_point).cdf
    return np.array([point.percentile for point in curve])


# --- analyze --------------------------------------------------------------------------


def cutoff_weights(curves: np.ndarray) -> np.ndarray:
    """How much each cutoff counts: the chance the pooled forecast puts next to it.

    ``curves`` is (version, repeat, cutoff). Cutoffs where every answer agrees the outcome
    will not land count for nothing, so a question's displayed range does not matter.
    """
    steps = np.diff(curves.mean(axis=(0, 1)))
    weights = np.concatenate([steps[:1] / 2, (steps[:-1] + steps[1:]) / 2, steps[-1:] / 2])
    return weights / weights.sum()


def compare(curves: np.ndarray) -> dict[str, Any]:
    """One question: the gap between versions, and the gaps that random dealing would give."""
    weights = cutoff_weights(curves)
    answers = curves.reshape(-1, curves.shape[-1])
    everyone = range(len(answers))

    def gap(group: tuple[int, ...]) -> float:
        rest = [i for i in everyone if i not in group]
        difference = answers[list(group)].mean(axis=0) - answers[rest].mean(axis=0)
        return float(np.sqrt((weights * difference**2).sum()))

    repeats = curves.shape[1]
    noise = float((curves.var(axis=1, ddof=1) * weights).sum())  # both versions' variances, added
    observed = gap(tuple(range(repeats)))
    return {
        "gap": observed,
        "variance": noise / 2,
        "true_shift_squared": observed**2 - noise / repeats,
        "dealt_gaps": [gap(group) for group in itertools.combinations(everyone, repeats)],
    }


def summarize(compared: list[dict[str, Any]], *, draws: int = 10_000) -> dict[str, float]:
    """The pre-set measurements, named as in replay.summarize so replay.verdict applies."""
    rng = np.random.default_rng(replay.SEED)
    n = len(compared)
    gaps = np.array([c["gap"] for c in compared])
    squared = np.array([c["true_shift_squared"] for c in compared])
    dealt = np.array([c["dealt_gaps"] for c in compared])
    by_chance = dealt[np.arange(n), rng.integers(0, dealt.shape[1], size=(draws, n))].mean(axis=1)
    typical = np.sqrt(np.clip(squared[rng.integers(0, n, size=(draws, n))].mean(axis=1), 0, None))
    return {
        "questions": n,
        "run_to_run_sd": float(np.sqrt(np.mean([c["variance"] for c in compared]))),
        "observed_gap": float(gaps.mean()),
        "gap_expected_by_chance": float(by_chance.mean()),
        "p_value": float((1 + (by_chance >= gaps.mean() - 1e-12).sum()) / (1 + draws)),
        "typical_true_shift": float(np.sqrt(max(0.0, squared.mean()))),
        "typical_true_shift_low": float(np.quantile(typical, 0.025)),
        "typical_true_shift_high": float(np.quantile(typical, 0.975)),
    }


def forecast_curves(calls: list[dict[str, Any]], questions: dict[str, Any]) -> dict[int, np.ndarray]:
    """Question id -> (version, repeat, cutoff), for questions with every answer usable.

    sibyl refuses an answer well outside a hard limit, such as a negative count. So does this.
    """
    cells: dict[int, dict[tuple[str, int], np.ndarray]] = {}
    for call in calls:
        if call[FIELD] is not None:
            question = load_question(questions[str(call["question_id"])])
            try:
                curve = chance_below(question, call[FIELD])
            except ValueError as refusal:
                print(f"Unusable: {call['question_id']} {call['version']} #{call['repeat']}: {refusal}")
                continue
            cells.setdefault(call["question_id"], {})[call["version"], call["repeat"]] = curve
    repeats = range(1, REPEATS + 1)
    return {
        qid: np.array([[cell[version, n] for n in repeats] for version in replay.VERSIONS])
        for qid, cell in sorted(cells.items())
        if all((version, n) in cell for version in replay.VERSIONS for n in repeats)
    }


def analyze(calls: list[dict[str, Any]], prompts: list[dict[str, Any]], questions: dict[str, Any]) -> dict[str, float]:
    curves = forecast_curves(calls, questions)
    if len(curves) < (1 - replay.MAX_LOST) * N_QUESTIONS:
        sys.exit(f"Only {len(curves)} of {N_QUESTIONS} questions have every answer: too many lost for a verdict")
    compared = {qid: compare(c) for qid, c in curves.items()}
    result = summarize(list(compared.values()))
    about = {row["question_id"]: row for row in prompts}

    def points(name: str) -> str:
        return f"{100 * result[name]:.1f}"

    unreadable = sum(call[FIELD] is None for call in calls)
    print(f"Questions compared: {len(curves)} of {N_QUESTIONS} ({len(calls)} answers saved, {unreadable} unreadable)")
    print(f"Same prompt, repeated: forecasts vary by {points('run_to_run_sd')} points (standard deviation)")
    print(
        f"Average gap between versions: {points('observed_gap')} points; "
        f"chance alone would give {points('gap_expected_by_chance')} (p = {result['p_value']:.3f})"
    )
    print(
        f"Typical true shift: {points('typical_true_shift')} points "
        f"(95% range {points('typical_true_shift_low')} to {points('typical_true_shift_high')})"
    )
    print(f"VERDICT: {replay.verdict(result)}")

    order = sorted(compared, key=lambda qid: -compared[qid]["gap"])
    squared = {qid: compared[qid]["true_shift_squared"] for qid in order}
    total = sum(squared.values())
    if total > 0:
        held = sum(sorted(squared.values(), reverse=True)[:TOP]) / total
        print(f"\nThe {TOP} largest questions hold {held:.0%} of the squared shift (an even spread would be 10%)")
    for unread, name in ((True, "a cited page would not open"), (False, "all others")):
        group = [compared[qid] for qid in order if about[qid]["source_page_unread"] is unread]
        if group:
            shift = np.sqrt(max(0.0, np.mean([c["true_shift_squared"] for c in group])))
            print(f"Typical true shift where {name}: {100 * shift:.1f} points ({len(group)} questions)")
    october = []
    for qid, curve in curves.items():
        then = chance_below(load_question(questions[str(qid)]), about[qid]["october_sonnet"])
        difference = curve[0].mean(axis=0) - then
        october.append(np.sqrt((cutoff_weights(curve) * difference**2).sum()))
    print(f"Check: replayed complete prompts land {100 * np.mean(october):.1f} points from October's Sonnet")

    top = sorted(squared, key=lambda qid: -squared[qid])[:TOP]
    print("\nSplits chosen after seeing the results:")
    for name, group in (
        (f"without the {TOP} largest", [qid for qid in order if qid not in top]),
        ("market prices", [qid for qid in order if qid in MARKET_PRICES]),
        ("everything else", [qid for qid in order if qid not in MARKET_PRICES]),
    ):
        part = summarize([compared[qid] for qid in group])
        low, high = 100 * part["typical_true_shift_low"], 100 * part["typical_true_shift_high"]
        print(
            f"  {name} ({len(group)}): typical true shift {100 * part['typical_true_shift']:.1f} "
            f"({low:.1f} to {high:.1f}), p = {part['p_value']:.3f}"
        )

    print("\nEvery question, largest gap first (two repeats cannot establish a shift for one question)")
    print("  gap  medians [with gap-fill | without]")
    for qid in order:
        medians = {
            version: [c[FIELD]["0.5"] for c in calls if c["question_id"] == qid and c["version"] == version]
            for version in replay.VERSIONS
        }
        runs = " | ".join(" ".join(f"{m:g}" for m in medians[version]) for version in replay.VERSIONS)
        flag = " [page unread]" if about[qid]["source_page_unread"] else ""
        print(f"{100 * compared[qid]['gap']:5.1f}  [{runs}]  {qid} {about[qid]['question'][:80]}{flag}")
    return result


# --- free checks ----------------------------------------------------------------------


def hard_limits(question: dict[str, Any]) -> tuple[float, float]:
    low = -np.inf if question["open_lower_bound"] else question["lower_bound"]
    high = np.inf if question["open_upper_bound"] else question["upper_bound"]
    return low, high


class FakeForecaster:
    """Answers like October's Sonnet, moved by known noise and a known shift.

    Both are in units of the forecast's own spread (half its 16%-84% width, roughly).
    """

    def __init__(self, prompts: list[dict[str, Any]], questions: dict[str, Any], noise: float, shift: float) -> None:
        self.rng = random.Random(replay.SEED)
        self.noise = noise
        self.limits = {row["prompt"]: hard_limits(questions[str(row["question_id"])]) for row in prompts}
        self.expected = {
            row["prompt"]: (
                row["october_sonnet"],
                0.0 if row["version"] == replay.COMPLETE else shift * (1 if row["question_id"] % 2 else -1),
            )
            for row in prompts
        }

    async def invoke(self, prompt: str) -> str:
        await asyncio.sleep(0)
        stated, shift = self.expected[prompt]
        spread = (stated["0.8"] - stated["0.2"]) / 1.68
        move = spread * (shift + self.rng.gauss(0, self.noise))
        low, high = self.limits[prompt]
        moved = {p: min(high, max(low, v + move)) for p, v in stated.items()}
        block = {"question_type": "numeric", "declared_percentiles": moved}
        return f"(fake answer)\n```json\n{json.dumps(block)}\n```"


def dry_run() -> None:
    prompts, questions = replay.read_jsonl(PROMPTS), json.loads(QUESTIONS.read_text())
    for label, shift in (("gap-fill changes nothing", 0.0), ("gap-fill moves forecasts by 0.5 spreads", 0.5)):
        out = FOLDER / "dry-run" / f"calls-shift-{shift:g}.jsonl"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.unlink(missing_ok=True)
        print(f"\n=== FAKE MODEL: {label} ===")
        with no_network():
            fake = FakeForecaster(prompts, questions, noise=0.15, shift=shift)
            asyncio.run(replay.make_calls(prompts, fake, out, repeats=REPEATS, read=read_percentiles, field=FIELD))
        analyze(replay.read_jsonl(out), prompts, questions)


def power(*, rounds: int = 100) -> None:
    """How often each verdict comes up when every question's forecast is a bell curve."""
    rng = np.random.default_rng(replay.SEED)
    cutoffs = np.linspace(-6, 6, 61)
    print("noise (spreads) | true shift (spreads = points) | too small | moved | undecided | range covers the truth")
    for noise in (0.1, 0.2, 0.4):
        for shift in (0.0, 0.1, 0.3, 0.6):
            verdicts: list[str] = []
            covered = 0
            exact = norm.cdf(cutoffs[None, None, :] - np.array([0.0, shift])[:, None, None])
            truth = compare(np.repeat(exact, REPEATS, axis=1))["gap"]
            for _ in range(rounds):
                centres = np.array([0.0, shift])[None, :, None] + rng.normal(0, noise, (N_QUESTIONS, 2, REPEATS))
                compared = [compare(norm.cdf(cutoffs - c[..., None])) for c in centres]
                result = summarize(compared, draws=500)
                verdicts.append(replay.verdict(result))
                covered += result["typical_true_shift_low"] - 1e-9 <= truth <= result["typical_true_shift_high"] + 1e-9
            names = ("TOO SMALL TO MATTER", "MOVED BEYOND CHANCE", "UNDECIDED")
            shares = " | ".join(f"{verdicts.count(name) / rounds:9.0%}" for name in names)
            print(f"{noise:15.1f} | {shift:15.1f} = {100 * truth:4.1f} | {shares} | {covered / rounds:.0%}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_command = commands.add_parser("prepare")
    prepare_command.add_argument("--backtests", type=Path, required=True, help="the main checkout's backtests/ folder")
    commands.add_parser("dry-run")
    commands.add_parser("power")
    run_command = commands.add_parser("run")
    run_command.add_argument("--max-usd", type=float, required=True, help="stop before this test's total passes this")
    commands.add_parser("analyze")
    args = parser.parse_args()
    logging.getLogger("sibyl").setLevel(logging.ERROR)

    if args.command == "prepare":
        FOLDER.mkdir(parents=True, exist_ok=True)
        rows, questions = prepare(args.backtests)
        PROMPTS.write_text("".join(json.dumps(row) + "\n" for row in rows))
        QUESTIONS.write_text(json.dumps(questions))
        replay.estimate_cost(rows, args.backtests, REPEATS)
    elif args.command == "dry-run":
        dry_run()
    elif args.command == "power":
        power()
    elif args.command == "run":
        options = {"repeats": REPEATS, "read": read_percentiles, "field": FIELD, "concurrency": 6}
        replay.paid_run(args.max_usd, prompts=PROMPTS, calls=CALLS, ledger=LEDGER, **options)
    else:
        analyze(replay.read_jsonl(CALLS), replay.read_jsonl(PROMPTS), json.loads(QUESTIONS.read_text()))


if __name__ == "__main__":
    main()
