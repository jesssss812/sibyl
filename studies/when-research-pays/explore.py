"""Stage 4: where does research help, and does a cheap signal find those events?

Reads the open half only. The measures, signals and predictions are in the plan,
docs/plans/2026-12-22-where-research-pays.md, and were written before the first run.

    python studies/when-research-pays/explore.py
"""

import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from reading_list import STRONG, has_opinion
from reproduce import DATA, as_data, name_key, rows_in

LABELS = Path(__file__).parent / "carry_over.csv"
HALVES = ((0, 1), (2, 3))  # which of the four tries each half uses
DRAWS, SEED = 10_000, 2026
SIGNALS = ("uncertainty", "models disagree", "tries disagree", "topic", "carries over")


def spread(tries: np.ndarray) -> float:
    """Run-to-run variance of a forecast (tries, options), summed over the options."""
    return float(tries.var(axis=0, ddof=1).sum()) if len(tries) > 1 else np.nan


def distance(tries: np.ndarray, target: np.ndarray) -> float:
    """Squared distance of one forecast from the target, averaged over tries."""
    return float(((tries - target) ** 2).sum(axis=1).mean())


def load_event(event: dict, half: str = "open") -> dict | None:
    """One event's forecasts as arrays: cells of (model, date) with both arms usable."""
    prices, strong = as_data(event["metadata"]["crowd_distributions"]), {name_key(m) for m in STRONG}
    found: dict = defaultdict(lambda: {"none": {}, "baseline": {}})
    for r in rows_in(DATA / half / f"{event['event_id']}.json"):
        model, step = name_key(r["modelName"]), r["stepIndex"]
        if model in strong and r["mode"] == "independent" and r["parseOk"] and has_opinion(prices[step]):
            if set(r["forecast"]) <= set(prices[step]):
                found[model, step][r["retrieval"]][r["rolloutIndex"]] = r["forecast"]
    cells = []
    for (model, step), arms in sorted(found.items()):
        if any(not any(t in arm for t in half) for arm in arms.values() for half in HALVES):
            continue
        names = list(dict.fromkeys([*prices[step], event["label"]]))
        row = {arm: {t: np.array([f.get(o, 0.0) for o in names]) for t, f in got.items()} for arm, got in arms.items()}
        market = np.array([prices[step].get(o, 0.0) for o in names])
        cells.append({"model": model, "step": step, "market": market, **row,
                      "outcome": np.array([float(o == event["label"]) for o in names])})  # fmt: skip
    return {"id": str(event["event_id"]), "topic": event["metadata"]["domain"], "cells": cells} if cells else None


def pick(arm: dict[int, np.ndarray], tries: tuple[int, ...]) -> np.ndarray:
    return np.array([arm[t] for t in tries if t in arm])


def measure(cells: list[dict], tries: tuple[int, ...]) -> dict[str, float]:
    """An event's benefit and its three numeric signals, from the given tries only."""
    out: dict[str, float] = {}
    for target in ("market", "outcome"):
        gains = [distance(pick(c["none"], tries), c[target]) - distance(pick(c["baseline"], tries), c[target])
                 for c in cells]  # fmt: skip
        out[target] = float(np.mean(gains))
    plain = [pick(c["none"], tries) for c in cells]
    out["uncertainty"] = float(np.mean([(1 - (p**2).sum(axis=1)).mean() for p in plain]))
    spreads = [spread(p) for p in plain if len(p) > 1]
    out["tries disagree"] = float(np.mean(spreads)) if spreads else 0.0
    apart = []
    for step in {c["step"] for c in cells}:
        views = np.array([p.mean(axis=0) for p, c in zip(plain, cells, strict=True) if c["step"] == step])
        apart.append(((views - views.mean(axis=0)) ** 2).sum(axis=1).mean())
    out["models disagree"] = float(np.mean(apart))
    return out


def earned(cells: list[dict]) -> dict[str, float]:
    """Gain and squared move between the two arms' average forecasts, corrected for noise."""
    move, gain = [], {"market": [], "outcome": []}
    for c in cells:
        no, yes = (pick(c[arm], (0, 1, 2, 3)) for arm in ("none", "baseline"))
        shift = ((yes.mean(axis=0) - no.mean(axis=0)) ** 2).sum()
        move.append(shift - spread(no) / len(no) - spread(yes) / len(yes))
        for target, gains in gain.items():
            gains.append((distance(no, c[target]) - spread(no)) - (distance(yes, c[target]) - spread(yes)))
    return {"move": float(np.nanmean(move)), **{t: float(np.nanmean(g)) for t, g in gain.items()}}


def others_on_topic(topics: list[str], benefit: np.ndarray) -> np.ndarray:
    """Each event's score is the average benefit of the other events on its topic."""
    names, everyone = np.array(topics), np.arange(len(topics))
    scores = []
    for i, topic in enumerate(topics):
        rest = benefit[(names == topic) & (everyone != i)]
        scores.append(rest.mean() if len(rest) else np.delete(benefit, i).mean())
    return np.array(scores)


def share(score: np.ndarray, value: np.ndarray, weights: np.ndarray, top: float = 0.5) -> tuple[np.ndarray, np.ndarray]:
    """Benefit held by the top part of events ranked by score, and the total, for each row of weights.

    Events that tie at the cut share the places that are left.
    """
    _, tie = np.unique(-np.round(score, 12), return_inverse=True)
    member = np.zeros((tie.max() + 1, len(score)))
    member[tie, np.arange(len(score))] = 1
    count, held = weights @ member.T, (weights * value) @ member.T
    before = np.cumsum(count, axis=1) - count
    room = np.clip(top * weights.sum(axis=1, keepdims=True) - before, 0, count)
    taken = np.divide(room, count, out=np.zeros_like(room), where=count > 0)
    return (held * taken).sum(axis=1), held.sum(axis=1)


def resamples(groups: list[str], rng: np.random.Generator) -> np.ndarray:
    """Row 0 counts every event once. Each later row draws whole groups with replacement."""
    _, group = np.unique(groups, return_inverse=True)
    n = group.max() + 1
    draws = rng.multinomial(n, np.full(n, 1 / n), size=DRAWS)
    return np.vstack([np.ones(len(groups)), draws[:, group]])


def split_share(
    scores: list[np.ndarray], values: list[np.ndarray], weights: np.ndarray, top: float = 0.5
) -> np.ndarray:
    """Rank on one half of the tries, measure on the other, then swap."""
    parts = [share(scores[h], values[1 - h], weights, top) for h in (0, 1)]
    return (parts[0][0] + parts[1][0]) / (parts[0][1] + parts[1][1])


def text(draws: np.ndarray, digits: int = 0, unit: str = "%") -> str:
    scale = 100 if unit == "%" else 1
    low, high = np.nanquantile(draws[1:], [0.025, 0.975])
    return f"{scale * draws[0]:.{digits}f}{unit} ({scale * low:.{digits}f} to {scale * high:.{digits}f})"


def main() -> None:
    labels = {r["event_id"]: r for r in csv.DictReader(LABELS.open())}
    opened = set(map(str, json.loads((DATA / "split.json").read_text())["open"]))
    questions = [json.loads(line) for line in (DATA / "questions.jsonl").read_text().splitlines()]
    events = [e for q in questions if str(q["event_id"]) in opened and (e := load_event(q))]
    for e in events:
        e |= {"label": labels[e["id"]], "half": [measure(e["cells"], h) for h in HALVES], "earned": earned(e["cells"])}
    rng = np.random.default_rng(SEED)
    fresh = [e for e in events if e["label"]["carries_over"] in ("yes", "no")]
    print(f"{len(events)} open events, {len(fresh)} of them not in Jess's reading")

    def column(which: list[dict], name: str) -> list[np.ndarray]:
        return [np.array([e["half"][h][name] for e in which]) for h in (0, 1)]

    def both(which: list[dict]) -> tuple[tuple[str, np.ndarray], ...]:
        single = resamples([e["id"] for e in which], rng)
        return ("single events", single), ("related groups", resamples([e["label"]["group"] for e in which], rng))

    print("\nCLAIM 1: is the benefit uneven? (share held by the top events, picked on the other tries)")
    for ways, weights in both(events):
        market = column(events, "market")
        total = (weights * sum(market) / 2).sum(axis=1) / weights.sum(axis=1)
        print(f"  resampling {ways}: average benefit {text(total, 3, '')}")
        print(f"    top half {text(split_share(market, market, weights))}, even would be 50%")
        print(f"    top tenth {text(split_share(market, market, weights, 0.1))}, even would be 10%")

    print("\nCLAIM 2: does a signal find them? (share held by the top half, chance is 50%)")
    signals = {name: column(fresh, name) for name in SIGNALS[:3]}
    topics = [e["topic"] for e in fresh]
    carries = np.array([float(e["label"]["carries_over"] == "yes") for e in fresh])
    for target in ("market", "outcome"):
        value = column(fresh, target)
        ranked = signals | {"topic": [others_on_topic(topics, v) for v in column(fresh, "market")],
                            "carries over": [carries, carries]}  # fmt: skip
        for ways, weights in both(fresh):
            print(f"  against the {target}, resampling {ways}")
            baseline = split_share(ranked["uncertainty"], value, weights)
            for name in SIGNALS:
                got = split_share(ranked[name], value, weights)
                print(f"    {name:16s} {text(got):22s} minus uncertainty: {text(got - baseline)}")
            print(f"    {'(benefit itself)':16s} {text(split_share(column(fresh, 'market'), value, weights))}")

    print("\nPREDICTIONS")
    parts = {k: np.array([e["earned"][k] for e in events]) for k in ("move", "market", "outcome")}
    for ways, weights in both(events):
        ratio = {t: (weights @ parts[t]) / (weights @ parts["move"]) for t in ("market", "outcome")}
        print(f"  1. gain / squared move, {ways}: outcomes {text(ratio['outcome'], 2, '')}, "
              f"market {text(ratio['market'], 2, '')}")  # fmt: skip
    print(f"     average squared move {parts['move'].mean():.3f}, gain on outcomes {parts['outcome'].mean():.3f}")
    value, unsure = column(fresh, "market"), signals["uncertainty"]
    little = []
    for h in (0, 1):
        top = value[1 - h][np.argsort(-unsure[h])[: len(fresh) // 2]]
        little.append(float((top < top.mean() / 2).mean()))
    print(f"  4. uncertain events that gain less than half of that group's average: {np.mean(little):.0%}")
    market = column(events, "market")
    for ways, weights in both(events):
        picks = [((market[h] < 0) * weights, market[1 - h]) for h in (0, 1)]
        later = sum((w * v).sum(axis=1) for w, v in picks) / sum(w.sum(axis=1) for w, _ in picks)
        print(f"  5. events hurt on one half of the tries average {text(later, 3, '')} on the other half, {ways}")
    print(f"     hurt on both halves: {((market[0] < 0) & (market[1] < 0)).sum()} of {len(events)}; "
          f"hurt on one: {((market[0] < 0) ^ (market[1] < 0)).sum()}")  # fmt: skip


if __name__ == "__main__":
    main()
