"""Stage 6: test the registered rule. The rule and the verdicts are fixed in the README.

python studies/when-research-pays/final_test.py open     # rehearsal, as often as needed
python studies/when-research-pays/final_test.py locked   # the real test, once
"""

import csv
import json
import sys
from pathlib import Path

import numpy as np
from explore import DATA, HALVES, SEED, load_event, measure, resamples, split_share, text
from reading_list import STRONG
from reproduce import name_key, rows_in

HERE = Path(__file__).parent
LABELS = {"open": HERE / "labels_open.csv", "locked": HERE / "labels_locked.csv"}
LABELLERS = ("opus_5_6", "opus_5_5", "sonnet_5_6")
RESULT = HERE / "final_test_result.txt"
CUT = 0.02  # "the models disagree", from the open half
TRIES = (0, 1, 2, 3)
MEASURES = {"market": "distance to the market", "outcome": "real outcomes"}


def majority(row: dict[str, str]) -> bool | None:
    """The label at least two of the three labellers gave. None if the event was not labelled."""
    votes = [row[name] for name in LABELLERS]
    if votes == ["", "", ""]:
        return None
    if not set(votes) <= {"yes", "no"}:
        raise ValueError(f"unusable labels for event {row['event_id']}: {votes}")
    return votes.count("yes") >= 2


def gap(yes: np.ndarray, value: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """Average benefit of the "yes" events minus that of the "no" events, for each row of weights."""

    def average(chosen: np.ndarray) -> np.ndarray:
        held = weights[:, chosen]
        return np.divide(
            held @ value[chosen], held.sum(axis=1), out=np.full(len(weights), np.nan), where=held.any(axis=1)
        )

    return average(yes) - average(~yes)


def above_zero(draws: np.ndarray) -> bool:
    return bool(draws[0] > 0 and np.nanquantile(draws[1:], 0.025) > 0)


def verdict(market: np.ndarray, outcome: np.ndarray) -> str:
    if above_zero(market):
        return "THE RULE HOLDS" if above_zero(outcome) else "PROMISING, NOT CONFIRMED"
    return "THE RULE FAILS"


def disagreement(cells: list[dict], one: int) -> float:
    """How far the models' forecasts without research sit from their average, using one try of each."""
    apart = []
    for step in {c["step"] for c in cells}:
        views = np.array([c["none"][one] for c in cells if c["step"] == step and one in c["none"]])
        if len(views) > 1:
            apart.append(((views - views.mean(axis=0)) ** 2).sum(axis=1).mean())
    return float(np.mean(apart)) if apart else 0.0


def costs(event: dict, half: str) -> dict[str, float]:
    """Average dollars for one forecast without research, one with it, and one plain forecast from every model."""
    kept, paid = {(c["model"], c["step"]) for c in event["cells"]}, {"none": {}, "baseline": {}}
    strong = {name_key(m) for m in STRONG}
    for r in rows_in(DATA / half / f"{event['id']}.json"):
        model = name_key(r["modelName"])
        if model in strong and r["mode"] == "independent":
            paid[r["retrieval"]].setdefault((model, r["stepIndex"]), []).append(r["usdTotal"])
    out = {arm: float(np.mean([usd for cell in kept for usd in cells[cell]])) for arm, cells in paid.items()}
    steps = {step for _, step in kept}
    return out | {"every": float(np.mean([sum(np.mean(paid["none"][m, s]) for m in strong) for s in steps]))}


def report(events: list[dict], weights: np.ndarray) -> list[str]:
    """Each event has: yes, half (two measures), all (one measure), checks (four) and usd."""
    yes = np.array([e["yes"] for e in events])
    lines = [f"{len(events)} events: {yes.sum()} yes, {(~yes).sum()} no", "", "MAIN TEST"]
    gaps = {k: gap(yes, np.array([e["all"][k] for e in events]), weights) for k in MEASURES}
    for k, name in MEASURES.items():
        value = np.array([e["all"][k] for e in events])
        lines.append(f"  {name}: yes {value[yes].mean():.3f}, no {value[~yes].mean():.3f}, gap {text(gaps[k], 3, '')}")
    lines += [
        f"  VERDICT: {verdict(gaps['market'], gaps['outcome'])}",
        "",
        "AGAINST UNCERTAINTY (share held by the top half)",
    ]
    better = []
    for k, name in MEASURES.items():
        value, unsure = ([np.array([e["half"][h][n] for e in events]) for h in (0, 1)] for n in (k, "uncertainty"))
        rule, other = (split_share(s, value, weights) for s in ([yes.astype(float)] * 2, unsure))
        better.append(above_zero(rule - other))
        lines.append(f"  {name}: rule {text(rule)}, uncertainty {text(other)}, difference {text(rule - other)}")
    lines += [
        f"  Better than uncertainty: {'yes' if all(better) else 'not shown'}",
        "",
        "SECOND QUESTION (no pass mark)",
    ]
    chosen = yes[:, None] & np.array([[c["apart"] > CUT for c in e["checks"]] for e in events])
    plain, paid, every = (np.array([e["usd"][k] for e in events]) for k in ("none", "baseline", "every"))
    check, part = every / len(STRONG), chosen.mean(axis=1)
    asked = check + part * paid + (1 - part) * np.maximum(plain - check, 0)
    everyone, total = np.ones_like(chosen), weights.sum(axis=1)
    rules = {"always research": (everyone, paid), "carries over": (chosen * 0 + yes[:, None], np.where(yes, paid, plain)),
             "and models disagree": (chosen, np.where(yes, asked, plain))}  # fmt: skip
    kept: dict = {}
    for rule, (picked, usd) in rules.items():
        kept[rule] = {"cost": (weights @ usd) / total}
        for k in MEASURES:
            value = np.array([[c[k] for c in e["checks"]] for e in events])
            kept[rule][k] = (weights @ (picked * value).mean(axis=1)) / (weights @ value.mean(axis=1))
        lines.append(f"  {rule:20s} researched {picked.mean(axis=1).sum():5.1f}, market {text(kept[rule]['market'])}, "
                     f"outcomes {text(kept[rule]['outcome'])}, ${text(kept[rule]['cost'], 2, '')} a forecast")  # fmt: skip
    a, b = kept["carries over"], kept["and models disagree"]
    lines.append(f"  second minus first: market {text(b['market'] - a['market'])}, "
                 f"outcomes {text(b['outcome'] - a['outcome'])}, ${text(b['cost'] - a['cost'], 2, '')}")  # fmt: skip
    return lines


def main(half: str) -> None:
    if half == "locked" and RESULT.exists():
        sys.exit(f"The locked half has been used. The result is in {RESULT.name}.")
    labels = {r["event_id"]: r for r in csv.DictReader(LABELS[half].open())}
    ids = set(map(str, json.loads((DATA / "split.json").read_text())[half]))
    if ids != set(labels):
        sys.exit(f"{LABELS[half].name} does not cover the {half} half")
    events = []
    for question in map(json.loads, (DATA / "questions.jsonl").read_text().splitlines()):
        row = labels.get(str(question["event_id"]))
        if not row or (yes := majority(row)) is None or not (e := load_event(question, half)):
            continue
        cells = e["cells"]
        checks = [measure(cells, tuple(u for u in TRIES if u != t)) | {"apart": disagreement(cells, t)} for t in TRIES]
        events.append({"yes": yes, "group": row["group"], "checks": checks,
                       "half": [measure(cells, h) for h in HALVES], "all": measure(cells, TRIES), "usd": costs(e, half)})  # fmt: skip
    weights = resamples([e["group"] for e in events], np.random.default_rng(SEED))
    lines = "\n".join([f"{half} half", *report(events, weights)])
    if half == "locked":
        RESULT.write_text(lines + "\n")
    print(lines)


if __name__ == "__main__":
    if sys.argv[1:] not in (["open"], ["locked"]):
        sys.exit(__doc__)
    main(sys.argv[1])
