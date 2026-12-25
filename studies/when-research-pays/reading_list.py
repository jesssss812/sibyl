"""Pick ten events from the open half for Jess to read, and hide the answers.

Benefit here is how much closer research brought the forecast to the market price,
averaged over the five strongest models and the usable forecast dates. Four events are
where that was largest, three started far from the market and got no closer, and three
started close to it. The order is shuffled, so the list gives no hint of the group.

    python studies/when-research-pays/reading_list.py
"""

import json
import random
from collections import defaultdict
from math import log
from statistics import mean

from reproduce import DATA, as_data, name_key, rows_in

STRONG = ("GPT-5.6 Sol", "GPT-5.5", "GPT-5.4", "Claude Opus 4.8", "Claude Opus 4.6")
GROUPS = {
    "helped": "Research helped most",
    "missed": "Far from the market, and research brought it no closer",
    "close": "Already close to the market without research",
}


def average(forecasts: list[dict[str, float]]) -> dict[str, float]:
    options = dict.fromkeys(o for f in forecasts for o in f)
    return {o: mean(f.get(o, 0.0) for f in forecasts) for o in options}


def distance(a: dict[str, float], b: dict[str, float]) -> float:
    return sum((a.get(o, 0.0) - b.get(o, 0.0)) ** 2 for o in {*a, *b})


def has_opinion(prices: dict[str, float] | None) -> bool:
    """False when there is no price, or four or more options are priced almost evenly.

    Newly opened markets often look like that. Moving towards them means nothing.
    """
    if not prices or len(prices) < 4:
        return bool(prices)
    return -sum(p * log(p) for p in prices.values() if p > 0) / log(len(prices)) <= 0.97


def measure(event: dict) -> dict:
    """Average distance to the market without and with research, over models and dates."""
    prices = as_data(event["metadata"]["crowd_distributions"])
    strong = {name_key(m): m for m in STRONG}
    cells = defaultdict(list)
    for r in rows_in(DATA / "open" / f"{event['event_id']}.json"):
        model, step = strong.get(name_key(r["modelName"])), r["stepIndex"]
        usable = r["parseOk"] and has_opinion(prices[step]) and set(r["forecast"]) <= set(prices[step])
        if model and usable and r["mode"] == "independent":
            cells[model, step, r["retrieval"]].append(r["forecast"])
    pairs = [(m, s) for m, s, setting in cells if setting == "none" and (m, s, "baseline") in cells]
    if not pairs:
        return {}
    gaps = [[distance(average(cells[m, s, setting]), prices[s]) for m, s in pairs] for setting in ("none", "baseline")]
    return {
        "event": event,
        "prices": prices,
        "cells": cells,
        "step": min(s for _, s in pairs),
        "before": mean(gaps[0]),
        "after": mean(gaps[1]),
    }


def choose(measured: list[dict]) -> list[tuple[str, dict]]:
    by_gain = sorted(measured, key=lambda m: m["after"] - m["before"])
    helped = by_gain[:4]
    far = sorted(measured, key=lambda m: -m["before"])[: len(measured) // 3]
    missed = sorted((m for m in far if m not in helped), key=lambda m: -m["after"] / m["before"])[:3]
    close = sorted((m for m in measured if m not in helped), key=lambda m: m["before"])[:3]
    picks = [(g, m) for g, ms in zip(GROUPS, (helped, missed, close), strict=True) for m in ms]
    random.Random(2026).shuffle(picks)
    return picks


def table(headers: list[str], columns: list[dict[str, float]], order: dict[str, float]) -> str:
    top = sorted(order, key=lambda o: -order[o])[:6]
    lines = ["| Option | " + " | ".join(headers) + " |", "| --- |" + " ---: |" * len(headers)]
    lines += [f"| {o} | " + " | ".join(f"{c.get(o, 0.0):.0%}" for c in columns) + " |" for o in top]
    hidden = len(order) - len(top)
    return "\n".join(lines) + (f"\n\nLess likely options not shown: {hidden}." if hidden else "")


def main() -> None:
    events = [json.loads(line) for line in (DATA / "questions.jsonl").read_text().splitlines()]
    opened = set(json.loads((DATA / "split.json").read_text())["open"])
    picks = choose([m for e in events if str(e["event_id"]) in opened and (m := measure(e))])
    asks, answers = [], []
    for number, (group, m) in enumerate(picks, 1):
        event, step = m["event"], m["step"]
        question, dates = as_data(event["metadata"]["question"]), as_data(event["metadata"]["forecast_dates"])
        plain = {x: average(m["cells"][x, step, "none"]) for x in STRONG if (x, step, "none") in m["cells"]}
        studied = {x: average(m["cells"][x, step, "baseline"]) for x in STRONG if (x, step, "baseline") in m["cells"]}
        cheap, dear = average(list(plain.values())), average(list(studied.values()))
        asks.append(
            f"## {number}. {question['title']}\n\nForecast date: {dates[step]}\n\n{question['body'].strip()}\n\n"
            f"Without research:\n\n{table(list(plain), list(plain.values()), cheap)}\n\n"
            "**Your guess** (research helps a lot / a little / not at all):\n\n**Why:**\n"
        )
        market = m["prices"][step]
        both = {o: max(f.get(o, 0.0) for f in (cheap, dear, market)) for o in {**cheap, **dear, **market}}
        answers.append(
            f"## {number}. {question['title']}\n\n**{GROUPS[group]}.** Distance to the market, averaged over "
            f"its usable dates: {m['before']:.3f} without research, {m['after']:.3f} with.\n\n"
            f"{table(['No research', 'With research', 'Market'], [cheap, dear, market], both)}\n\n"
            f"What happened: {event['label']}\n"
        )
    out = DATA / "reading"
    out.mkdir(exist_ok=True)
    (out / "answers.md").write_text(
        "# Answers\n\nFive-model averages on the date shown in the questions. The market is a guide to what "
        "was knowable, not the truth: compare it with what happened.\n\n" + "\n".join(answers)
    )
    if (out / "questions.md").exists():
        raise SystemExit("questions.md already exists and may hold notes; left as it is")
    (out / "questions.md").write_text(
        "# Can you tell where research would help?\n\nFor each event, guess before opening `answers.md`. The "
        "models see the same question you do. Each column is one model's average over four tries.\n\n" + "\n".join(asks)
    )


if __name__ == "__main__":
    main()
