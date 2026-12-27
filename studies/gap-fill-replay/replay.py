"""Did the gap-filling research step change sibyl's October 2026 forecasts?

README.md holds the question, the validity checks and the analysis rules. Commands:

    prepare   rebuild the 23 October prompts, with and without the gap-fill section (free)
    dry-run   push all 138 prompts through a fake model with the network blocked (free)
    power     simulate what the design can and cannot detect (free)
    run       make the real calls (PAID: needs the operator's go for this specific run)
    analyze   apply the analysis rules to the saved answers (free)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import re
import sqlite3
import statistics
import sys
from collections.abc import Callable
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Protocol

import numpy as np
from forecasting_tools import BinaryQuestion, GeneralLlm

from sibyl.common.forecast_context import forecast_times
from sibyl.config.models import REASONING_MODEL_CONFIG, ModelTier, active_tier
from sibyl.config.settings import BINARY_PROB_MAX, BINARY_PROB_MIN, FORECASTER_SOFT_DEADLINE, MODEL_TIER_ENV
from sibyl.eval.ablation.offline_replay import no_network
from sibyl.forecasting.prompts import binary_prompt
from sibyl.forecasting.structured_output_schema import BinaryStructured, parse_structured_block

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"  # gitignored
PROMPTS = RESULTS / "prompts.jsonl"
CALLS = RESULTS / "calls.jsonl"
LEDGER = RESULTS / "spend.sqlite3"

MODEL = "openrouter/anthropic/claude-sonnet-5.5"
EFFORT = "high"  # the October setting for this model
USD_PER_INPUT_TOKEN = 2e-6
USD_PER_OUTPUT_TOKEN = 10e-6
GRANT_HOLD_PER_CALL_USD = Decimal("0.25")  # held until the charge is known; October's largest was $0.09

COMPLETE = "complete"
WITHOUT = "without_gap_fill"
VERSIONS = (COMPLETE, WITHOUT)
REPEATS = 3
N_QUESTIONS = 23

GAP_FILL_HEADING = "## Targeted Gap-Fill (second pass)"
GAP_FILL_START = f"\n\n---\n\n{GAP_FILL_HEADING}\n\n"  # as research/orchestrator.py appends it
GAP_FILL_V2_HEADING = "## Agentic Research Findings"

# Fixed before any results. See "Analysis" in README.md.
SMALL_SHIFT = 0.03
MAX_LOST = 0.05  # share of questions; docs/strategy/eval-strategy.md, rule 6
PUBLISH_FLOOR, PUBLISH_CEILING = 0.05, 0.95
SEED = 20261222


# --- prepare --------------------------------------------------------------------------


def logged_briefings(backtests: Path) -> tuple[dict[str, str], dict[int, str]]:
    """The exact briefing each forecaster was given, and Sonnet's own October answer.

    The orchestrator logs the briefing in the same breath as it returns it to the
    forecasters. A log entry ends where the next timestamped line begins.
    """
    briefings: dict[str, str] = {}
    answers: dict[int, str] = {}
    next_entry = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", re.M)
    for path in sorted((backtests / "minibench_runs").glob("minibench-2026-10-19*.log")):
        text = path.read_text()
        for match in re.finditer(r"Found Research for URL (\S+?):\n", text):
            end = next_entry.search(text, match.end())
            if match.group(1) in briefings:
                raise ValueError(f"{match.group(1)} was researched twice; which briefing was used is ambiguous")
            briefings[match.group(1)] = text[match.end() : end.start() if end else None].rstrip("\n")
        for match in re.finditer(
            rf"LLM OUTPUT \| Model: {re.escape(MODEL)} \| Question: (\d+) \|.*?\n=+\n(.*?)\n=+\nEND LLM OUTPUT",
            text,
            re.S,
        ):
            answers[int(match.group(1))] = match.group(2)
    return briefings, answers


def archived_briefings(research_outputs: Path) -> dict[int, str]:
    """The research archive's own copy, which covers the round's first 43 questions."""
    records = [
        json.loads(line)
        for path in sorted(research_outputs.glob("minibench-2026-10-18_to_20/research_*.jsonl"))
        for line in path.read_text().splitlines()
    ]
    return {record["qid"]: record["research_text"] for record in records}


def october_calls(backtests: Path) -> dict[tuple[int, str], tuple[int, int, datetime]]:
    """(question, model) -> billed input tokens, output tokens and start time, from the spend ledger."""
    uri = f"file:{backtests / 'experiment_grant_spend.sqlite3'}?mode=ro"
    with sqlite3.connect(uri, uri=True) as db:
        rows = db.execute(
            "SELECT question_id, model, prompt_tokens, completion_tokens, started_at FROM attempts "
            "WHERE stage = 'forecaster' AND status = 'succeeded' AND question_id IS NOT NULL AND prompt_tokens > 0"
        ).fetchall()
    return {
        (int(qid), model): (tokens_in, tokens_out, datetime.fromisoformat(at).replace(tzinfo=timezone.utc))
        for qid, model, tokens_in, tokens_out, at in rows
    }


def split_off_gap_fill(briefing: str) -> str:
    """The briefing without its gap-fill section, which is always the last one."""
    if briefing.count(GAP_FILL_HEADING) != 1 or GAP_FILL_V2_HEADING in briefing:
        raise ValueError("expected exactly one gap-fill section and no agentic section")
    before, _ = briefing.split(GAP_FILL_START)
    return before


def rebuild_prompts(
    backtests: Path,
    kinds: tuple[str, ...],
    n_questions: int,
    *,
    load: Callable[[dict[str, Any]], Any],
    read: Callable[[str], Any],
    write: Callable[[Any, str], str],
) -> list[dict[str, Any]]:
    """Both versions of October's prompt for every question of these kinds, checked against its bill.

    ``load`` builds the question from its saved record, ``read`` turns an answer into a
    forecast, and ``write`` builds the prompt from a question and a briefing.
    """
    import tiktoken

    encoder = tiktoken.get_encoding("o200k_base")
    briefings, sonnet_answers = logged_briefings(backtests)
    archive = archived_briefings(backtests.parent / "research_outputs")
    ledger = october_calls(backtests)
    rows: list[dict[str, Any]] = []
    token_offsets: set[int] = set()

    for path in sorted((backtests / "minibench_runs").glob("minibench-2026-10-*/forecasts/*.json")):
        for report in json.loads(path.read_text()):
            if report["question"]["question_type"] not in kinds:
                continue
            question = load(report["question"])
            qid = question.id_of_question
            assert qid is not None and question.page_url is not None
            briefing = briefings[question.page_url]
            if qid in archive and archive[qid].strip() != briefing.strip():
                raise ValueError(f"question {qid}: the log and the archive disagree about the briefing")
            october_forecast = read(sonnet_answers[qid])
            if october_forecast is None:
                raise ValueError(f"question {qid}: Sonnet's October forecast cannot be read from the log")

            billed_in, _, called_at = ledger[qid, MODEL]
            # The prompt states today's date, so the clock is set to October's.
            with forecast_times({qid: called_at}):
                prompts = {
                    COMPLETE: write(question, briefing),
                    WITHOUT: write(question, split_off_gap_fill(briefing)),
                }
            check_only_gap_fill_removed(prompts[COMPLETE], prompts[WITHOUT])
            sol_tokens = len(encoder.encode(prompts[COMPLETE], disallowed_special=()))
            token_offsets.add(ledger[qid, "openrouter/openai/gpt-6-sol"][0] - sol_tokens)

            for version, prompt in prompts.items():
                rows.append(
                    {
                        "question_id": qid,
                        "question": question.question_text,
                        "version": version,
                        "october_sonnet": october_forecast,
                        # Billed for the complete prompt; scaled by length for the shorter one.
                        "input_tokens": round(billed_in * len(prompt) / len(prompts[COMPLETE])),
                        "prompt": prompt,
                    }
                )

    if len(rows) != n_questions * len(VERSIONS):
        raise ValueError(f"expected {n_questions} questions, built {len(rows) / len(VERSIONS):g}")
    # A chat request adds a fixed few tokens. One offset across every question means each
    # rebuilt prompt is as long, to the token, as the one October was billed for.
    if len(token_offsets) != 1:
        raise ValueError(f"rebuilt prompts do not match October's billed tokens: offsets {sorted(token_offsets)}")
    print(f"Rebuilt {len(rows)} prompts. Token counts match October's bill (fixed offset {token_offsets.pop()}).")
    return rows


def prepare(backtests: Path) -> list[dict[str, Any]]:
    return rebuild_prompts(
        backtests,
        ("binary",),
        N_QUESTIONS,
        load=BinaryQuestion.model_validate,
        read=read_probability,
        write=binary_prompt,
    )


def check_only_gap_fill_removed(complete: str, without: str) -> None:
    """The shorter prompt must be the complete one with a single run of lines taken out."""
    full, short = complete.splitlines(), without.splitlines()
    head = 0
    while head < len(short) and full[head] == short[head]:
        head += 1
    tail = len(short) - head
    removed = full[head : len(full) - tail]
    if full[len(full) - tail :] != short[head:] or GAP_FILL_HEADING not in removed:
        raise ValueError("removing the section changed something else in the prompt")
    if "gap-fill" in without.lower():
        raise ValueError("the shorter prompt still mentions gap-fill")


# --- run ------------------------------------------------------------------------------


class Forecaster(Protocol):
    async def invoke(self, prompt: str) -> str: ...


def read_probability(answer: str) -> float | None:
    block = parse_structured_block(answer, "binary")
    return block.posterior_prob if isinstance(block, BinaryStructured) else None


def planned_calls(prompts: list[dict[str, Any]], repeats: int = REPEATS) -> list[tuple[dict[str, Any], int]]:
    """Every (prompt, repeat), shuffled within each repeat so both versions share any drift."""
    rng = random.Random(SEED)
    plan = []
    for repeat in range(1, repeats + 1):
        batch = [(row, repeat) for row in prompts]
        rng.shuffle(batch)
        plan += batch
    return plan


async def make_calls(
    prompts: list[dict[str, Any]],
    llm: Forecaster,
    out: Path,
    *,
    spent_usd: Callable[[], float] = lambda: 0.0,
    max_usd: float = float("inf"),
    concurrency: int = 4,
    repeats: int = REPEATS,
    read: Callable[[str], Any] = read_probability,
    field: str = "probability",
) -> None:
    """Make every call not already saved in ``out``, stopping short of the budget or after 5 failures.

    ``read`` turns an answer into the forecast saved under ``field``, or None if it cannot.
    """
    from sibyl.platform.funding import spend_question
    from sibyl.platform.llm_retry import invoke_with_broad_retry

    saved = read_jsonl(out) if out.exists() else []
    # An unreadable answer counts as made. Asking again until one can be read would favour some answers.
    done = {(c["question_id"], c["version"], c["repeat"]) for c in saved}
    todo = [(r, n) for r, n in planned_calls(prompts, repeats) if (r["question_id"], r["version"], n) not in done]
    print(f"{len(done)} answers already saved; {len(todo)} calls to make.")
    slots = asyncio.Semaphore(concurrency)
    in_flight = 0.0
    failures = 0
    stopped = ""

    async def one(row: dict[str, Any], repeat: int) -> None:
        nonlocal in_flight, failures, stopped
        async with slots:
            # Room for four times October's longest answer to any question.
            allowance = row["input_tokens"] * USD_PER_INPUT_TOKEN + 12_600 * USD_PER_OUTPUT_TOKEN
            if not stopped and spent_usd() + in_flight + allowance > max_usd:
                stopped = f"the next call could pass the ${max_usd:g} limit"
            if stopped:
                return
            in_flight += allowance
            try:
                with spend_question(row["question_id"]):
                    answer = await invoke_with_broad_retry(
                        lambda: llm.invoke(row["prompt"]),
                        wall_timeout=FORECASTER_SOFT_DEADLINE,
                        label="gap_fill_replay",
                    )
            except Exception as exc:
                failures += 1
                print(f"FAILED {row['question_id']} {row['version']} #{repeat}: {type(exc).__name__}", flush=True)
                if failures >= 5:
                    stopped = "five calls failed"
                return
            finally:
                in_flight -= allowance
            record = {
                "question_id": row["question_id"],
                "version": row["version"],
                "repeat": repeat,
                field: read(answer),
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "answer": answer,
            }
            with out.open("a") as sink:
                sink.write(json.dumps(record) + "\n")
            print(f"{row['question_id']} {row['version']:<17} #{repeat}  {summary_of(record[field])}", flush=True)

    await asyncio.gather(*(one(row, repeat) for row, repeat in todo))
    if stopped:
        print(f"STOPPED EARLY: {stopped}. Saved answers are kept; the same command resumes.")


def summary_of(forecast: Any) -> str:
    """A probability as it is, or a range forecast's median."""
    return f"median {forecast['0.5']:g}" if isinstance(forecast, dict) else str(forecast)


def october_sonnet(api_key: str) -> GeneralLlm:
    """October's Sonnet client, pinned to one key so no other account can be charged."""
    settings = {**REASONING_MODEL_CONFIG, "allowed_tries": 1}
    return GeneralLlm(model=MODEL, api_key=api_key, reasoning={"effort": EFFORT}, **settings)


def paid_run(
    max_usd: float,
    *,
    prompts: Path | None = None,
    calls: Path | None = None,
    ledger: Path | None = None,
    **options: Any,
) -> None:
    """Make the real calls. The paths default to this file's, looked up now so a test can redirect them."""
    if active_tier() is not ModelTier.PROD:
        sys.exit(f"This command spends money. Set {MODEL_TIER_ENV}=prod to ask for that, once the operator says go.")
    prompts, calls, ledger = prompts or PROMPTS, calls or CALLS, ledger or LEDGER
    from sibyl.platform.experiment_funding import GRANT_ALLOCATION_USD, GRANT_KEY_ENV, GRANT_RESERVE_USD, SpendLedger
    from sibyl.platform.funding import SPEND_LEDGER_ENV, apply_funding_seam, configure_funding, open_run_funding
    from sibyl.platform.llm_stage import label_stage

    # The study keeps its own ledger, so the round's ledger is never written to.
    os.environ[SPEND_LEDGER_ENV] = str(ledger)
    spending = SpendLedger(ledger)

    def spent() -> Decimal:
        """Across every run of this test. A call whose charge is unknown counts as the amount held for it."""
        return GRANT_ALLOCATION_USD - GRANT_RESERVE_USD - Decimal(spending.summary()["remaining_local_usd"])

    # This run may only use what earlier runs left. The ledger checks that before every request,
    # retries included; make_calls checks it before every call.
    left = Decimal(str(max_usd)) - spent()
    if left < GRANT_HOLD_PER_CALL_USD:
        sys.exit(f"Earlier runs spent or still hold ${spent():.2f}, which leaves no room for a call under ${max_usd:g}")
    funding = open_run_funding(
        f"gap-fill-replay-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}",
        grant_budget_usd=left,
        grant_reserve_per_call_usd=GRANT_HOLD_PER_CALL_USD,
    )
    if funding is None or not funding.grant_key:
        sys.exit(f"{GRANT_KEY_ENV} is not set, or the study's spend ledger cannot be opened")
    configure_funding(funding)
    apply_funding_seam()

    # When the grant is refused, sibyl resends on the client's own key. Making that the grant
    # key too means a refusal fails the call instead of charging the personal key.
    llm = october_sonnet(funding.grant_key)
    label_stage(llm, "gap_fill_replay")
    asyncio.run(
        make_calls(read_jsonl(prompts), llm, calls, spent_usd=lambda: float(spent()), max_usd=max_usd, **options)
    )
    print(f"Spent on this test so far, counting unknown charges as the amount held: ${spent():.2f}")


# --- analyze --------------------------------------------------------------------------


def forecast_table(
    calls: list[dict[str, Any]], low: float = BINARY_PROB_MIN, high: float = BINARY_PROB_MAX
) -> tuple[list[int], np.ndarray]:
    """Question ids, and forecasts shaped (question, version, repeat) held within [low, high].

    Only questions with every answer readable are kept, so both versions are compared on
    equal terms; the caller reports how many were dropped.
    """
    cells: dict[int, dict[tuple[str, int], float]] = {}
    for call in calls:
        if call["probability"] is not None:
            cells.setdefault(call["question_id"], {})[call["version"], call["repeat"]] = call["probability"]
    keys = [(version, repeat) for version in VERSIONS for repeat in range(1, REPEATS + 1)]
    ids = sorted(qid for qid, cell in cells.items() if all(key in cell for key in keys))
    values = np.array([[cells[qid][key] for key in keys] for qid in ids]).reshape(len(ids), len(VERSIONS), REPEATS)
    return ids, np.clip(values, low, high)


def true_shift_squared(table: np.ndarray) -> np.ndarray:
    """Per question: the squared gap between version averages, less what chance alone would add."""
    gap = table[:, 0].mean(axis=1) - table[:, 1].mean(axis=1)
    return gap**2 - table.var(axis=2, ddof=1).sum(axis=1) / table.shape[2]


def summarize(table: np.ndarray, *, draws: int = 10_000) -> dict[str, float]:
    """The pre-set measurements. All shifts are in probability (0.03 = 3 points).

    The typical true shift is a root mean square, so a few large moves can set its size.
    """
    rng = np.random.default_rng(SEED)
    n, _, repeats = table.shape
    gap = table[:, 0].mean(axis=1) - table[:, 1].mean(axis=1)
    observed = float(np.abs(gap).mean())

    # Chance: deal each question's six forecasts into two groups at random, many times.
    pooled = np.broadcast_to(table.reshape(n, -1), (draws, n, 2 * repeats))
    dealt = rng.permuted(pooled, axis=2)
    by_chance = np.abs(dealt[..., :repeats].mean(axis=2) - dealt[..., repeats:].mean(axis=2)).mean(axis=1)

    resampled = rng.integers(0, n, size=(draws, n))
    typical = np.sqrt(np.clip(true_shift_squared(table)[resampled].mean(axis=1), 0, None))
    direction = gap[resampled].mean(axis=1)
    return {
        "questions": n,
        "run_to_run_sd": float(np.sqrt(table.var(axis=2, ddof=1).mean())),
        "observed_gap": observed,
        "gap_expected_by_chance": float(by_chance.mean()),
        "p_value": float((1 + (by_chance >= observed - 1e-12).sum()) / (1 + draws)),
        "typical_true_shift": float(np.sqrt(max(0.0, true_shift_squared(table).mean()))),
        "typical_true_shift_low": float(np.quantile(typical, 0.025)),
        "typical_true_shift_high": float(np.quantile(typical, 0.975)),
        "average_direction": float(gap.mean()),
        "average_direction_low": float(np.quantile(direction, 0.025)),
        "average_direction_high": float(np.quantile(direction, 0.975)),
    }


def verdict(result: dict[str, float]) -> str:
    """The three outcomes fixed in README.md."""
    if result["typical_true_shift_high"] < SMALL_SHIFT:
        return "TOO SMALL TO MATTER"
    if result["p_value"] < 0.05:
        return "MOVED BEYOND CHANCE"
    return "UNDECIDED"


def analyze(calls: list[dict[str, Any]], prompts: list[dict[str, Any]]) -> dict[str, float]:
    ids, table = forecast_table(calls)
    if len(ids) < (1 - MAX_LOST) * N_QUESTIONS:
        sys.exit(f"Only {len(ids)} of {N_QUESTIONS} questions have every answer: too many lost for a verdict")
    unreadable = sum(call["probability"] is None for call in calls)
    result = summarize(table)

    def points(name: str) -> str:
        return f"{100 * result[name]:.1f}"

    print(f"Questions compared: {len(ids)} of {N_QUESTIONS} ({len(calls)} answers saved, {unreadable} unreadable)")
    print(f"Same prompt, repeated: forecasts vary by {points('run_to_run_sd')} points (standard deviation)")
    print(
        f"Average gap between versions: {points('observed_gap')} points; "
        f"chance alone would give {points('gap_expected_by_chance')} (p = {result['p_value']:.3f})"
    )
    print(
        f"Typical true shift: {points('typical_true_shift')} points "
        f"(95% range {points('typical_true_shift_low')} to {points('typical_true_shift_high')})"
    )
    print(
        f"Direction: gap-fill moved forecasts {100 * result['average_direction']:+.1f} points on average "
        f"({100 * result['average_direction_low']:+.1f} to {100 * result['average_direction_high']:+.1f})"
    )
    gaps = table[:, 0].mean(axis=1) - table[:, 1].mean(axis=1)
    print(f"The middle question's gap, chance included: {100 * np.median(np.abs(gaps)):.1f} points")
    print(f"VERDICT: {verdict(result)}")

    _, published = forecast_table(calls, PUBLISH_FLOOR, PUBLISH_CEILING)
    limited = summarize(published)
    print(
        f"\nAfter sibyl's 5%-95% publishing limits: typical true shift {100 * limited['typical_true_shift']:.1f} "
        f"points (up to {100 * limited['typical_true_shift_high']:.1f}), p = {limited['p_value']:.3f}"
    )

    squared = true_shift_squared(table)
    if squared.sum() > 0:
        rest = summarize(np.delete(table, squared.argmax(), axis=0))
        low, high = 100 * rest["typical_true_shift_low"], 100 * rest["typical_true_shift_high"]
        print(f"The largest question holds {squared.max() / squared.sum():.0%} of the squared shift")
        print(
            f"Without it (split chosen after seeing the results): typical true shift "
            f"{100 * rest['typical_true_shift']:.1f} points ({low:.1f} to {high:.1f})"
        )

    about = {row["question_id"]: row for row in prompts}
    october_gap = [abs(table[i, 0].mean() - about[qid]["october_sonnet"]) for i, qid in enumerate(ids)]
    print(
        f"Check: replayed complete prompts land {100 * statistics.mean(october_gap):.1f} points from October's Sonnet"
    )
    print("\nEvery question, largest gap first (three repeats cannot establish a shift for one question)")
    print("   gap  [with gap-fill | without]")
    for i in np.argsort(-np.abs(gaps)):
        runs = " | ".join(" ".join(f"{100 * p:3.0f}" for p in table[i, v]) for v in range(2))
        print(f"  {100 * gaps[i]:+5.1f}  [{runs}]  {about[ids[i]]['question'][:90]}")
    return result


# --- free checks ----------------------------------------------------------------------


class FakeForecaster:
    """Answers like Sonnet, with known noise and a known shift when gap-fill is missing."""

    def __init__(self, prompts: list[dict[str, Any]], noise: float, shift: float) -> None:
        self.rng = random.Random(SEED)
        self.noise = noise
        self.expected = {
            row["prompt"]: row["october_sonnet"]
            + (0 if row["version"] == COMPLETE else shift * (1 if row["question_id"] % 2 else -1))
            for row in prompts
        }

    async def invoke(self, prompt: str) -> str:
        await asyncio.sleep(0)
        p = min(0.98, max(0.02, self.rng.gauss(self.expected[prompt], self.noise)))
        return f'(fake answer)\n```json\n{{"question_type": "binary", "posterior_prob": {p:.3f}}}\n```'


def dry_run() -> None:
    prompts = read_jsonl(PROMPTS)
    for label, shift in (("gap-fill changes nothing", 0.0), ("gap-fill moves every forecast 10 points", 0.10)):
        out = RESULTS / "dry-run" / f"calls-shift-{shift:g}.jsonl"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.unlink(missing_ok=True)
        print(f"\n=== FAKE MODEL: {label} ===")
        with no_network():
            asyncio.run(make_calls(prompts, FakeForecaster(prompts, noise=0.03, shift=shift), out))
        analyze(read_jsonl(out), prompts)


def estimate_cost(prompts: list[dict[str, Any]], backtests: Path, repeats: int = REPEATS) -> None:
    answers = [
        out
        for (qid, model), (_, out, _) in october_calls(backtests).items()
        if model == MODEL and qid in {row["question_id"] for row in prompts}
    ]
    calls = len(prompts) * repeats
    tokens_in = repeats * sum(row["input_tokens"] for row in prompts)
    typical = tokens_in * USD_PER_INPUT_TOKEN + calls * statistics.mean(answers) * USD_PER_OUTPUT_TOKEN
    high = tokens_in * USD_PER_INPUT_TOKEN + calls * max(answers) * USD_PER_OUTPUT_TOKEN
    print(f"Calls: {len(prompts) // 2} questions x 2 versions x {repeats} repeats = {calls}")
    print(
        f"Input: {tokens_in:,} tokens. Answers in October: {statistics.mean(answers):.0f} on average, {max(answers)} at most."
    )
    print(f"Expected cost ${typical:.2f}; ${high:.2f} if every answer were as long as October's longest.")


def power(prompts: list[dict[str, Any]], *, rounds: int = 300) -> None:
    """How often each verdict comes up, for known noise and known shifts."""
    rng = np.random.default_rng(SEED)
    base = np.array([row["october_sonnet"] for row in prompts if row["version"] == COMPLETE])
    print("run-to-run SD | true shift | too small | moved | undecided | 95% range covers the truth")
    for noise in (0.02, 0.04, 0.06):
        for shift in (0.0, 0.02, 0.05, 0.08):
            verdicts: list[str] = []
            covered = 0
            for _ in range(rounds):
                centre = np.stack([base, base + shift * rng.choice([-1, 1], size=len(base))], axis=1)
                centre = np.clip(centre, BINARY_PROB_MIN, BINARY_PROB_MAX)
                table = np.clip(rng.normal(centre[..., None], noise, (*centre.shape, REPEATS)), 0.02, 0.98)
                result = summarize(table, draws=500)
                verdicts.append(verdict(result))
                truth = float(np.sqrt(((centre[:, 0] - centre[:, 1]) ** 2).mean()))
                covered += result["typical_true_shift_low"] - 1e-9 <= truth <= result["typical_true_shift_high"] + 1e-9
            share = {
                name: verdicts.count(name) / rounds
                for name in ("TOO SMALL TO MATTER", "MOVED BEYOND CHANCE", "UNDECIDED")
            }
            print(
                f"{100 * noise:13.0f} | {100 * shift:10.0f} | "
                + " | ".join(f"{v:9.0%}" for v in share.values())
                + f" | {covered / rounds:.0%}"
            )


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_command = commands.add_parser("prepare")
    prepare_command.add_argument("--backtests", type=Path, required=True, help="the main checkout's backtests/ folder")
    commands.add_parser("dry-run")
    commands.add_parser("power")
    run_command = commands.add_parser("run")
    run_command.add_argument(
        "--max-usd", type=float, required=True, help="stop before this test's total could pass this"
    )
    commands.add_parser("analyze")
    args = parser.parse_args()

    if args.command == "prepare":
        RESULTS.mkdir(exist_ok=True)
        rows = prepare(args.backtests)
        PROMPTS.write_text("".join(json.dumps(row) + "\n" for row in rows))
        estimate_cost(rows, args.backtests)
    elif args.command == "dry-run":
        dry_run()
    elif args.command == "power":
        power(read_jsonl(PROMPTS))
    elif args.command == "run":
        paid_run(args.max_usd)
    else:
        analyze(read_jsonl(CALLS), read_jsonl(PROMPTS))


if __name__ == "__main__":
    main()
