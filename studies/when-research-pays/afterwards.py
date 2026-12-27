"""What the README says beyond the registered test: what we noticed later, and the early numbers.

final_test.py and the labels stay exactly as they were published before the test, so anything worked
out since is here, along with the loading and the sums that chart.py draws. Nothing printed here is
a confirmed result.

    python studies/when-research-pays/afterwards.py
"""

import csv
import json
import sys
from pathlib import Path

import explore
import final_test
import numpy as np
from explore import HALVES, SEED, earned, load_event, measure, resamples, split_share, text
from final_test import CUT, MEASURES, TRIES, above_zero, costs, disagreement, gap, majority, report
from reading_list import STRONG

FIRST_LABELS = Path(__file__).parent / "carry_over.csv"
BULGARIA = "bulgaria election"
RULED_NO = {"375204", "301324"}  # Jess's rulings after the test: Claude's days down, Cherfilus-McCormick


def averaged(cells: list[dict], tries: tuple[int, ...]) -> dict[str, float]:
    """An event's benefit when the models' forecasts are averaged into one before measuring.

    `measure` scores each model alone, so part of its benefit is the models' own spread, which is
    also the "models disagree" signal. Averaging takes that spread out.
    """
    dates: dict[str, list[float]] = {k: [] for k in MEASURES}
    for step in {c["step"] for c in cells}:
        gains: dict[str, list[float]] = {k: [] for k in MEASURES}
        for t in tries:
            both = [c for c in cells if c["step"] == step and t in c["none"] and t in c["baseline"]]
            if both:
                no, yes = (np.mean([c[arm][t] for c in both], axis=0) for arm in ("none", "baseline"))
                for k in MEASURES:
                    gains[k].append(((no - both[0][k]) ** 2).sum() - ((yes - both[0][k]) ** 2).sum())
        for k in MEASURES:
            dates[k] += [float(np.mean(gains[k]))] if gains[k] else []
    return {f"{k} averaged": float(np.mean(v)) for k, v in dates.items()}


def load(half: str, first: bool = False) -> list[dict]:
    """The half's events in the order the final test used. "yes" is None for the ten Jess read."""
    path = FIRST_LABELS if first else final_test.LABELS[half]
    labels, events = {r["event_id"]: r for r in csv.DictReader(path.open())}, []
    for question in map(json.loads, (explore.DATA / "questions.jsonl").read_text().splitlines()):
        name = str(question["event_id"])
        if name not in labels or not (e := load_event(question, half)):
            continue
        row, cells = labels[name], e["cells"]
        rest = {t: tuple(u for u in TRIES if u != t) for t in TRIES}
        events.append({
            "id": name, "topic": e["topic"], "group": row["group"], "usd": costs(e, half), "earned": earned(cells),
            "yes": {"yes": True, "no": False}.get(row["carries_over"]) if first else majority(row),
            "half": [measure(cells, h) for h in HALVES], "all": measure(cells, TRIES),
            "checks": [measure(cells, r) | averaged(cells, r) | {"apart": disagreement(cells, t)} for t, r in rest.items()],
        })  # fmt: skip
    return events


def ways_to_spend(events: list[dict], weights: np.ndarray) -> dict[str, dict[str, np.ndarray]]:
    """Cost per forecast, benefit kept, and benefit kept beyond choosing at random for the same money.

    "disagree" shares the cost of the check between five models that forecast every question anyway.
    "disagree, averaged" is the same, with the five forecasts averaged into one before measuring.
    "disagree, one forecast" makes a single forecast pay for the whole check.
    """
    plain, paid, every = (np.array([e["usd"][k] for e in events]) for k in ("none", "baseline", "every"))
    yes = np.array([e["yes"] for e in events])
    apart = np.array([[c["apart"] > CUT for c in e["checks"]] for e in events])
    check, part, total = every / len(STRONG), apart.mean(axis=1), weights.sum(axis=1)
    shared = check + part * paid + (1 - part) * np.maximum(plain - check, 0)
    never, always = (weights @ plain) / total, (weights @ paid) / total
    out = {"never": {"cost": never}, "always": {"cost": always}}
    for name, picked, usd, kind in (
        ("rule", np.repeat(yes[:, None], len(TRIES), axis=1), np.where(yes, paid, plain), ""),
        ("disagree", apart, shared, ""),
        ("disagree, averaged", apart, shared, " averaged"),
        ("disagree, one forecast", apart, every + part * paid, ""),
    ):
        cost = (weights @ usd) / total
        out[name] = {"cost": cost, "random": (cost - never) / (always - never)}
        for k in MEASURES:
            value = np.array([[c[k + kind] for c in e["checks"]] for e in events])
            kept = (weights @ (picked * value).mean(axis=1)) / (weights @ value.mean(axis=1))
            out[name] |= {k: kept, f"{k} beyond random": kept - out[name]["random"]}
    return out


def match_final_test(events: list[dict]) -> tuple[np.ndarray, dict[str, dict[str, np.ndarray]]]:
    """The locked half's resamples and ways to spend, once they match what the final test printed."""
    weights, saved = resamples([e["group"] for e in events], np.random.default_rng(SEED)), final_test.RESULT.read_text()
    ways = ways_to_spend(events, weights)
    rule, printed = ways["rule"], next(line for line in saved.splitlines() if line.startswith("  carries over"))
    mine = f"market {text(rule['market'])}, outcomes {text(rule['outcome'])}, ${text(rule['cost'], 2, '')} a forecast"
    if "\n".join(["locked half", *report(events, weights)]) + "\n" != saved or not printed.endswith(mine):
        sys.exit(f"These events do not reproduce {final_test.RESULT.name}, so nothing was worked out from them.")
    return weights, ways


def chance_of_passing(events: list[dict], rng: np.random.Generator, rounds: int = 500, draws: int = 1000) -> float:
    """How often the registered test would pass on new events that look just like these."""
    _, group = np.unique([e["group"] for e in events], return_inverse=True)
    yes, n = np.array([e["yes"] for e in events]), group.max() + 1
    values = [np.array([e["all"][k] for e in events]) for k in MEASURES]
    passed = 0
    for new in rng.multinomial(n, np.full(n, 1 / n), size=rounds):
        weights = np.vstack([new, rng.multinomial(n, new / n, size=draws)])[:, group].astype(float)
        passed += all(above_zero(gap(yes, value, weights)) for value in values)
    return passed / rounds


def describe(events: list[dict]) -> None:
    """How uneven the benefit is, who was hurt, and what the signal finds."""
    weights = resamples([e["group"] for e in events], np.random.default_rng(SEED))
    market = [np.array([e["half"][h]["market"] for e in events]) for h in (0, 1)]
    print(f"  top tenth holds {text(split_share(market, market, weights, 0.1))} of the market benefit")
    moved = {k: np.array([e["earned"][k] for e in events]) for k in ("move", "outcome")}
    print(f"  gain on outcomes / squared move {text((weights @ moved['outcome']) / (weights @ moved['move']), 2, '')}")
    for k, name in MEASURES.items():
        hurt = sum(all(h[k] < 0 for h in e["half"]) for e in events)
        print(f"  worse on both halves of the tries, by {name}: {hurt} of {len(events)}")
    fresh = [e for e in events if e["yes"] is not None]
    weights = resamples([e["group"] for e in fresh], np.random.default_rng(SEED))
    yes, groups = np.array([e["yes"] for e in fresh]), np.array([e["group"] for e in fresh])
    for k, name in MEASURES.items():
        score, value = ([np.array([e["half"][h][n] for e in fresh]) for h in (0, 1)] for n in ("models disagree", k))
        every = np.array([e["all"][k] for e in fresh])
        print(f"  {name}: top half by disagreement holds {text(split_share(score, value, weights))} ({len(fresh)} events); "
              f"average benefit yes {every[yes].mean():.3f}, no {every[~yes].mean():.3f}")  # fmt: skip
        vote = groups == BULGARIA
        if vote.any():
            print(
                f"    Bulgaria's election, {vote.sum()} events: {every[vote].mean():.3f}; no without it {every[~yes & ~vote].mean():.3f}"
            )


def changed(locked: list[dict], opened: list[dict]) -> dict[str, list[dict]]:
    """The final test's events with one thing changed at a time."""
    seen = {e["group"] for e in opened}
    return {
        "with Jess's rulings": [e | {"yes": e["yes"] and e["id"] not in RULED_NO} for e in locked],
        "without groups that are also in the earlier half": [e for e in locked if e["group"] not in seen],
        "without Bulgaria's election": [e for e in locked if e["group"] != BULGARIA],
    }


def in_brief(events: list[dict]) -> str:
    """The registered comparison and the ways to spend, in one line."""
    weights = resamples([e["group"] for e in events], np.random.default_rng(SEED))
    yes, ways = np.array([e["yes"] for e in events]), ways_to_spend(events, weights)
    gaps = [f"{k} {text(gap(yes, np.array([e['all'][k] for e in events]), weights), 3, '')}" for k in MEASURES]
    kept = [
        f"{w} keeps {ways[w]['market'][0]:.0%} against {ways[w]['random'][0]:.0%} at random"
        for w in ("rule", "disagree")
    ]
    return f"{len(events)} events, gap {', '.join(gaps)}; {', '.join(kept)}"


def main() -> None:
    first, opened, locked = load("open", first=True), load("open"), load("locked")
    _, ways = match_final_test(locked)
    print("EARLIER HALF, WITH THE LABELS THE FINAL TEST USED")
    describe(opened)
    print("\nLATER HALF")
    describe(locked)

    print("\nWAYS TO SPEND, LATER HALF")
    for name, way in ways.items():
        print(f"  {name}: ${text(way['cost'], 2, '')} a forecast")
        for k in way:
            if k != "cost":
                print(f"    {k}: {text(way[k])}")

    print("\nTHE FINAL TEST, CHANGED")
    for name, events in changed(locked, opened).items():
        print(f"  {name}: {in_brief(events)}")

    print("\nEARLIER HALF, WITH THE FIRST LABELS (the numbers the rule was registered with)")
    fresh = [e for e in first if e["yes"] is not None]
    print("\n".join(report(fresh, resamples([e["group"] for e in fresh], np.random.default_rng(SEED)))))
    print(f"Without sports: {in_brief([e for e in fresh if e['topic'] != 'sports'])}")
    print(
        f"Chance of passing if the later half looked the same: {chance_of_passing(fresh, np.random.default_rng(SEED)):.0%}"
    )


if __name__ == "__main__":
    main()
