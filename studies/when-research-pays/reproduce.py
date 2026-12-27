"""Recreate the paper's Table 2 from the raw forecasts (arXiv 2609.28876).

This is the one script that reads the locked half before the rule is registered. It
prints only averages over all 230 events that the paper already published.

    python studies/when-research-pays/reproduce.py
"""

import ast
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

DATA = Path(__file__).parent / "data"
# Table 2: Brier with no tools, with tools (memory-free), with tools and memory.
PAPER = {
    "GPT-5.6 Sol": (0.650, 0.554, 0.546),
    "GPT-5.5": (0.698, 0.564, 0.571),
    "GPT-5.4": (0.708, 0.586, 0.583),
    "Claude Opus 4.8": (0.725, 0.589, 0.605),
    "Claude Opus 4.6": (0.762, 0.603, 0.598),
    "GLM-5": (0.731, 0.625, 0.632),
    "Qwen3.5-397B": (0.759, 0.639, 0.643),
    "Kimi K2.5": (0.773, 0.637, 0.658),
    "MiniMax M2.5": (0.758, 0.654, 0.640),
    "DeepSeek-V3.2": (0.805, 0.655, 0.666),
    "gpt-oss-120b": (0.896, 0.699, 0.696),
    "Nemotron 3 Super": (0.882, 0.695, 0.688),
}
PAPER_UNIFORM, PAPER_MARKET = 0.771, 0.498
SETTINGS = (("none", "independent"), ("baseline", "independent"), ("baseline", "sequential"))


def name_key(name: str) -> str:
    """The files say "Opus 4.8 max" where the paper says "Claude Opus 4.8"."""
    return "".join(c for c in name.lower() if c.isalnum()).removeprefix("claude").removesuffix("max")


def as_data(value: object) -> list:
    """Some metadata fields hold a Python literal as text."""
    return ast.literal_eval(value) if isinstance(value, str) else value  # type: ignore[return-value]


def brier(forecast: dict[str, float], outcome: str) -> float:
    """Brier over the named options; a winner the forecast never names counts as 0%."""
    return sum((p - (label == outcome)) ** 2 for label, p in {outcome: 0.0, **forecast}.items())


def rows_in(path: Path) -> list[dict]:
    body = json.loads(path.read_text())
    return body if isinstance(body, list) else next(v for v in body.values() if isinstance(v, list))


def main() -> None:
    questions = {str(q["event_id"]): q for q in map(json.loads, (DATA / "questions.jsonl").read_text().splitlines())}
    stored, mine, unusable, off = defaultdict(list), defaultdict(list), defaultdict(int), 0
    for path in sorted(p for half in ("open", "locked") for p in (DATA / half).glob("*.json")):
        for r in rows_in(path):
            key = (name_key(r["modelName"]), r["retrieval"], r["mode"])
            stored[key].append(r["brier"])
            unusable[key] += not r["parseOk"]
            if r["parseOk"] and r["forecast"]:
                score = brier(r["forecast"], r["resolvedLabel"])
                off += abs(score - r["brier"]) > 1e-6
                mine[key].append(score)
            else:
                mine[key].append(r["brier"])
    worst = 0.0
    print(f"{'model':18s} {'paper':>21s}   {'recomputed':>21s}   forecasts  unusable")
    for model, published in PAPER.items():
        keys = [(name_key(model), *s) for s in SETTINGS]
        got = [mean(mine[k]) for k in keys]
        worst = max(worst, *(abs(a - b) for a, b in zip(got, published, strict=True)))
        cells = "  ".join(f"{x:.3f}" for x in published), "  ".join(f"{x:.3f}" for x in got)
        bad = " ".join(f"{unusable[k] / len(mine[k]):.1%}" for k in keys)
        print(f"{model:18s} {cells[0]:>21s}   {cells[1]:>21s}   {[len(mine[k]) for k in keys]}  {bad}")
    market, uniform = [], []
    for q in questions.values():
        for dist in as_data(q["metadata"]["crowd_distributions"]):
            if dist:
                market.append(brier(dist, q["label"]))
                uniform.append(1 - 1 / len(dist))
    print(f"market {mean(market):.3f} (paper {PAPER_MARKET}), uniform {mean(uniform):.3f} (paper {PAPER_UNIFORM})")
    print(f"largest gap to the paper's table: {worst:.4f}; rows whose stored score differs from mine: {off}")


if __name__ == "__main__":
    main()
