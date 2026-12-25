"""The hurricane question again, as if sibyl's page reader had opened the page it resolves on.

README.md, "Follow-up: the hurricane question with the page", holds the rules. Commands:

    prepare       build the prompts from replay.py's saved ones (free)
    run           make the real calls (PAID: needs the operator's go for this specific run)
    run-warning   the storm table again, with the page reader's new warning (PAID, same)
    analyze       compare the versions with the two already measured (free)
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from datetime import datetime, timezone
from typing import Any

import replay

from sibyl.research.resolution_source import FetchResult, format_resolution_sections

FOLDER = replay.RESULTS / "fixed-page"  # gitignored
PROMPTS = FOLDER / "prompts.jsonl"
CALLS = FOLDER / "calls.jsonl"
LEDGER = FOLDER / "spend.sqlite3"
WARNED_PROMPTS = FOLDER / "warned-prompts.jsonl"
WARNED_CALLS = FOLDER / "warned-calls.jsonl"
WARNED_LEDGER = FOLDER / "warned-spend.sqlite3"

QUESTION = 46357
REPEATS = 6
PAGE = "https://tropical.atmos.colostate.edu/Realtime/index.php?loc=northeastpacific"
FETCHED = datetime(2026, 10, 19, 3, 31, tzinfo=timezone.utc)
SNAPSHOT_HEADING = "## Resolution Source Snapshot\n"
UNREAD_NOTE = (
    "\n\n[Note: 1 other cited resolution source(s) could not be fetched: "
    "tropical.atmos.colostate.edu: error — weight accordingly.]"
)

# The page as sibyl's reader extracts it, wound back to the forecast (03:31 UTC on October 19).
# Archived copies from October 3 and December 13 agree on every storm that had ended by the
# first, so finished storms are not revised and their rows are used as they are. Trudy was
# still active: its row counts the National Hurricane Center's official track through 00:00 UTC
# on October 19. Storms that formed later are left out.
STORMS = """\
| 2026 | 1C | LALA | 8/13-8/28 | 115 | 947 | 14.75 | 5.75 | 1.25 | 24.6 |
| 2026 | 2C | MOKE | 8/21-8/24 | 45 | 994 | 2.50 | 0.00 | 0.00 | 1.6 |
| 2026 | 1 | AMANDA | 6/3-6/6 | 40 | 1004 | 3.25 | 0.00 | 0.00 | 1.7 |
| 2026 | 2 | BORIS | 6/8-6/9 | 40 | 1001 | 1.25 | 0.00 | 0.00 | 0.7 |
| 2026 | 3 | CRISTINA | 6/8-6/10 | 40 | 1004 | 2.25 | 0.00 | 0.00 | 1.2 |
| 2026 | 4 | DOUGLAS | 7/1-7/3 | 35 | 1003 | 1.50 | 0.00 | 0.00 | 0.7 |
| 2026 | 5 | ELIDA | 7/15-7/20 | 60 | 990 | 5.50 | 0.00 | 0.00 | 5.7 |
| 2026 | 6 | FAUSTO | 7/19-7/29 | 90 | 967 | 9.75 | 7.00 | 0.00 | 18.7 |
| 2026 | 7 | GENEVIEVE | 7/24-8/2 | 140 | 924 | 9.25 | 5.00 | 3.25 | 26.4 |
| 2026 | 8 | HERNAN | 8/13-8/14 | 40 | 1003 | 1.50 | 0.00 | 0.00 | 0.9 |
| 2026 | 9 | ISELLE | 8/23-8/26 | 60 | 988 | 3.50 | 0.00 | 0.00 | 3.5 |
| 2026 | 10 | JULIO | 8/25-8/25 | 45 | 1001 | 0.75 | 0.00 | 0.00 | 0.5 |
| 2026 | 11 | KARINA | 8/27-9/7 | 125 | 940 | 10.50 | 6.50 | 3.75 | 31.3 |
| 2026 | 12 | LOWELL | 8/27-9/10 | 140 | 922 | 14.25 | 7.50 | 5.75 | 44.3 |
| 2026 | 13 | MARIE | 9/1-9/8 | 85 | 967 | 7.25 | 4.25 | 0.00 | 13.5 |
| 2026 | 14 | NORBERT | 9/10-9/14 | 55 | 996 | 4.75 | 0.00 | 0.00 | 3.7 |
| 2026 | 3C | NOLO | 9/24-10/10 | 135 | 929 | 16.75 | 10.25 | 4.50 | 43.8 |
| 2026 | 15 | ODALYS | 9/20-9/27 | 115 | 946 | 7.75 | 4.25 | 1.25 | 16.3 |
| 2026 | 16 | POLO | 9/21-9/29 | 155 | 892 | 9.00 | 8.00 | 7.00 | 50.2 |
| 2026 | 17 | RACHEL | 9/27-10/11 | 105 | 950 | 13.50 | 8.00 | 0.75 | 26.7 |
| 2026 | 18 | SIMON | 10/7-10/16 | 135 | 928 | 9.00 | 6.00 | 2.25 | 27.0 |
| 2026 | 19 | TRUDY | 10/13-10/19 | 105 | 956 | 5.50 | 4.00 | 0.25 | 12.6 |"""
PAGE_TEXT = f"""\
Skip to main content
Real-Time Northeast Pacific Ocean Statistics by Storm for 2026
| Year | Storm# | Name | Dates TC Active | Max Wind (kts) | MSLP (mb) | Named Storm Days | Hurricane Days | Major Hurricane Days | Accumulated Cyclone Energy |
{STORMS}
 All columns that are underlined are sortable.
Northeast Pacific Ocean storm statistics were last modified: October 18 2026 21:00 MT
Statistics calculated from operational best tracks of the National Hurricane Center/Central Pacific Hurricane Center. Available online
here:"""
# The page draws the season total from a separate file, which sibyl's reader does not open. That
# file gives 341.4 through October 18; Trudy added 0.6 at 00:00 UTC. The total is below the
# table's sum because the table counts all of Nolo, part of which was west of the date line.
OFFICIAL_TOTAL = "Current Season Northeast Pacific Ocean ACE: 342.0"

PAGES = {"table": PAGE_TEXT, "table_and_total": f"{PAGE_TEXT}\n\n{OFFICIAL_TOTAL}"}

# What the page reader's warning said on 2026-12-23 on archived copies of the question's two
# pages: the storm page of October 3 and climatlas.com of October 5.
MISSING_DATA = {
    PAGE: "data file https://tropical.atmos.colostate.edu/Includes/Documents/Realtime/northeastpacificacetodatevsclimo.csv",
    "https://climatlas.com/tropical/": "empty chart or table progChart; "
    "data file https://climatlas.com/tropical/watch/data/rt_fixes.json",
}
WARNING = (
    "[Warning: this page fills in some content with scripts or embedded frames, and that content is "
    "missing from the text below: {missing}. The official total or the latest figure may be "
    "part of it. Do not treat a number you add up from the rows below as the official one.]"
)


def with_page(prompt: str, page_text: str) -> str:
    """The prompt sibyl would have built if the page had opened."""
    before, rest = prompt.split(SNAPSHOT_HEADING)
    snapshot, after = rest.split(UNREAD_NOTE)
    other = re.search(r"### (https://climatlas\S+)\n\(fetched 2026-10-19\)\n\n(.*)", snapshot, re.S)
    if other is None:
        raise ValueError("the other cited page is not where it was expected")
    pages = [(PAGE, page_text), (other[1], other[2])]
    results = [
        FetchResult(url=url, status="success", text=text, http_status=200, content_type="text/html")
        for url, text in pages
    ]
    return before + SNAPSHOT_HEADING + format_resolution_sections(results, FETCHED) + after


def with_warnings(prompt: str) -> str:
    """The same prompt with each page's warning where the reader puts it, above the page's text."""
    for url, missing in MISSING_DATA.items():
        heading = f"### {url}\n(fetched {FETCHED:%Y-%m-%d})\n\n"
        if prompt.count(heading) != 1:
            raise ValueError(f"expected one section for {url}")
        prompt = prompt.replace(heading, f"{heading}{WARNING.format(missing=missing)}\n\n")
    return prompt


def warned(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """The version that misled Sonnet, the storm table without gap-fill, now with the warnings."""
    [row] = [row for row in rows if row["version"] == f"table/{replay.WITHOUT}"]
    prompt = with_warnings(row["prompt"])
    tokens = round(row["input_tokens"] * len(prompt) / len(row["prompt"]))
    return {**row, "version": f"table_warned/{replay.WITHOUT}", "prompt": prompt, "input_tokens": tokens}


def prepare() -> list[dict[str, Any]]:
    rows = []
    for row in replay.read_jsonl(replay.PROMPTS):
        if row["question_id"] == QUESTION:
            for name, page_text in PAGES.items():
                prompt = with_page(row["prompt"], page_text)
                tokens = round(row["input_tokens"] * len(prompt) / len(row["prompt"]))
                version = f"{name}/{row['version']}"
                rows.append({**row, "version": version, "prompt": prompt, "input_tokens": tokens})
    if len(rows) != 4:
        raise ValueError(f"expected 4 prompts, built {len(rows)}")
    return rows


def analyze(calls: list[dict[str, Any]], before: list[dict[str, Any]]) -> None:
    def answers(source: list[dict[str, Any]], version: str) -> list[float]:
        return [
            100 * c["probability"]
            for c in source
            if c["question_id"] == QUESTION and c["version"] == version and c["probability"] is not None
        ]

    print(f"{'What the page reader showed':<32} {'without gap-fill':>28} {'with gap-fill':>28}   gap-fill's move")
    for name, label in (("", "page unread, as in October"), ("table", "storm table"), ("table_and_total", "+ total")):
        source, prefix = (calls, f"{name}/") if name else (before, "")
        without = answers(source, prefix + replay.WITHOUT)
        complete = answers(source, prefix + replay.COMPLETE)
        if min(len(without), len(complete)) < 2:
            sys.exit("not enough answers")
        move = statistics.mean(complete) - statistics.mean(without)
        error = (statistics.variance(complete) / len(complete) + statistics.variance(without) / len(without)) ** 0.5
        cells = [f"{statistics.mean(a):.1f} ({' '.join(f'{p:.0f}' for p in a)})" for a in (without, complete)]
        print(f"{label:<32} {cells[0]:>28} {cells[1]:>28}   {move:+.1f} (standard error {error:.1f})")


def analyze_warning(calls: list[dict[str, Any]], warned_calls: list[dict[str, Any]]) -> None:
    """Whether the warning moves the misled forecast most of the way to the one with the official total."""

    def answers(source: list[dict[str, Any]], version: str) -> list[float]:
        return [100 * c["probability"] for c in source if c["version"] == version and c["probability"] is not None]

    table = answers(calls, f"table/{replay.WITHOUT}")
    total = answers(calls, f"table_and_total/{replay.WITHOUT}")
    with_warning = answers(warned_calls, f"table_warned/{replay.WITHOUT}")
    if len(with_warning) < 2:
        sys.exit("not enough answers")
    print("\nThe page reader's warning, without gap-fill")
    for label, group in (("storm table", table), ("+ warning", with_warning), ("+ total instead", total)):
        print(f"{label:<32} {statistics.mean(group):5.1f} ({' '.join(f'{p:.0f}' for p in group)})")
    halfway = (statistics.mean(table) + statistics.mean(total)) / 2
    works = statistics.mean(with_warning) < halfway
    print(f"Halfway point: {halfway:.1f}. VERDICT: {'THE WARNING WORKS' if works else 'THE WARNING IS NOT ENOUGH'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare")
    for name in ("run", "run-warning"):
        run_command = commands.add_parser(name)
        run_command.add_argument(
            "--max-usd", type=float, required=True, help="stop before this test's total passes this"
        )
    commands.add_parser("analyze")
    args = parser.parse_args()

    if args.command == "prepare":
        FOLDER.mkdir(parents=True, exist_ok=True)
        rows = prepare()
        PROMPTS.write_text("".join(json.dumps(row) + "\n" for row in rows))
        WARNED_PROMPTS.write_text(json.dumps(warned(rows)) + "\n")
        tokens = REPEATS * sum(row["input_tokens"] for row in rows)
        output = len(rows) * REPEATS * 2_500
        cost = tokens * replay.USD_PER_INPUT_TOKEN + output * replay.USD_PER_OUTPUT_TOKEN
        print(f"{len(rows)} prompts x {REPEATS} repeats = {len(rows) * REPEATS} calls, about ${cost:.2f}")
    elif args.command == "run":
        replay.paid_run(args.max_usd, prompts=PROMPTS, calls=CALLS, ledger=LEDGER, repeats=REPEATS)
    elif args.command == "run-warning":
        # One at a time: the money left holds room for only one long answer at once.
        paths = {"prompts": WARNED_PROMPTS, "calls": WARNED_CALLS, "ledger": WARNED_LEDGER}
        replay.paid_run(args.max_usd, **paths, repeats=REPEATS, concurrency=1)
    else:
        analyze(replay.read_jsonl(CALLS), replay.read_jsonl(replay.CALLS))
        if WARNED_CALLS.exists():
            analyze_warning(replay.read_jsonl(CALLS), replay.read_jsonl(WARNED_CALLS))


if __name__ == "__main__":
    main()
