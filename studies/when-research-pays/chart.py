"""Stage 7: draw the benefit each way of spending keeps, against what it costs.

Uses the locked half after the final test, and stops unless it reproduces final_test_result.txt.
afterwards.py works out the numbers and prints them.
"Models disagree" on its own was looked at only after the test, so it is drawn hollow.

    python studies/when-research-pays/chart.py
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from afterwards import load, match_final_test
from final_test import HERE, MEASURES

IMAGE = HERE / "benefit_against_cost.png"
INK, QUIET, GRID, BLUE, ORANGE = "#191919", "#666666", "#e6e6e6", "#257de0", "#f47230"


def draw(ways: dict[str, dict[str, np.ndarray]]) -> None:
    plt.rcParams |= {"font.family": ["Helvetica Neue", "Arial", "DejaVu Sans"], "font.size": 11, "text.color": INK}
    figure, panels = plt.subplots(1, 2, figsize=(10, 5.4), sharey=True)
    low, high = ways["never"]["cost"][0], ways["always"]["cost"][0]
    for panel, (k, name) in zip(panels, MEASURES.items(), strict=True):
        panel.plot([low, high], [0, 100], color=QUIET, lw=1.5, dashes=(4, 2.7), zorder=2)
        panel.plot([low, high], [0, 100], "o", ms=9, color=QUIET, mec="white", mew=1.5, zorder=3)
        panel.annotate("Never research", (low, 0), (10, 0), textcoords="offset points", color=QUIET, va="center",
                       bbox={"fc": "white", "ec": "none", "pad": 1.5})  # fmt: skip
        panel.annotate("Always research", (high, 100), (-10, 5), textcoords="offset points", color=QUIET, ha="right")
        panel.annotate("Chosen at random", (0.95, 100 * (0.95 - low) / (high - low)), (9, -13),
                       textcoords="offset points", color=QUIET)  # fmt: skip
        for way, color, fill, label in (("rule", BLUE, BLUE, "Registered rule"),
                                        ("disagree", ORANGE, "white", "Models disagree*")):  # fmt: skip
            x, y = ways[way]["cost"][0], 100 * ways[way][k][0]
            ends = 100 * np.nanquantile(ways[way][k][1:], [0.025, 0.975])
            panel.plot([x, x], ends, color=color, lw=2, solid_capstyle="round", zorder=4)
            panel.plot(x, y, "o", ms=11, color=fill, mec=color, mew=2.2, zorder=5)
            # Each label goes on the side of its point that the diagonal and the other range leave empty.
            right = way == "rule" and k == "outcome"
            panel.annotate(f"{label}: {y:.0f}%", (x, 92 if way == "disagree" else y),
                           (12 if right else -12, 0), textcoords="offset points",
                           ha="left" if right else "right", va="center")  # fmt: skip
        panel.set_title(f"Measured by {name}", loc="left", fontsize=11.5, color=INK, pad=10)
        panel.set_xlim(0, 4.5)
        panel.set_ylim(-6, 112)
        panel.set_xticks(range(5), [f"${v}" for v in range(5)])
        panel.set_yticks(range(0, 101, 25), [f"{v}%" for v in range(0, 101, 25)])
        panel.set_xlabel("Average cost of one forecast", color=QUIET)
        panel.grid(axis="y", color=GRID, lw=0.8)
        panel.set_axisbelow(True)
        panel.tick_params(length=0, colors=QUIET)
        panel.spines[:].set_visible(False)
    panels[0].set_ylabel("Share of research's benefit kept", color=QUIET)
    figure.text(0.012, 0.955, "The registered rule did not clearly beat choosing at random", fontsize=15, weight="bold")
    figure.text(
        0.012, 0.905, "115 later events, set aside until the rule was public. Bars show 95% ranges.", color=QUIET
    )
    figure.text(0.012, 0.02, "*Looked at after the test, so not confirmed. Its cost assumes five models forecast every "
                "question. Data: Forecast-Dojo (CC-BY-4.0).", color=QUIET, fontsize=9.5)  # fmt: skip
    figure.subplots_adjust(left=0.075, right=0.985, top=0.8, bottom=0.165, wspace=0.06)
    figure.savefig(IMAGE, dpi=200, facecolor="white")


def main() -> None:
    _, ways = match_final_test(load("locked"))
    draw(ways)
    print(f"Saved {IMAGE.name}")


if __name__ == "__main__":
    main()
