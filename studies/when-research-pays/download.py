"""Fetch the Forecast-Dojo files at pinned versions and split the events by date.

The split uses only each event's scheduled dates, and is fixed before any forecast is
downloaded. The later half goes straight to ``data/locked/`` and is only checksummed.

    python studies/when-research-pays/download.py
"""

import hashlib
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).parent / "data"
HUB = "https://huggingface.co"
QUESTIONS = ("liqinye/Forecast-Dojo", "e8b17d100f1874b9a9dd54f50b4d17301f36545d")
FORECASTS = ("liqinye/Forecast-Dojo-Trajectories", "9f7d81043e8a9a9c31ab5e29f084bf2f9dec952e")
FOLDER = "paper-v1-cd98a865/trajectories"


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=120) as response:  # noqa: S310 - fixed https host
        return response.read()


def split_events(events: list[dict]) -> dict[str, list[str]]:
    """Earlier half open, later half locked, ordered by last forecast date then id."""
    ordered = sorted(events, key=lambda e: (max(e["metadata"]["forecast_dates"]), str(e["event_id"])))
    ids = [str(e["event_id"]) for e in ordered]
    middle = len(ids) // 2
    return {"open": ids[:middle], "locked": ids[middle:]}


def main() -> None:
    DATA.mkdir(exist_ok=True)
    repo, revision = QUESTIONS
    raw = fetch(f"{HUB}/datasets/{repo}/resolve/{revision}/data/eval.jsonl")
    (DATA / "questions.jsonl").write_bytes(raw)
    split = split_events([json.loads(line) for line in raw.decode().splitlines() if line.strip()])
    (DATA / "split.json").write_text(json.dumps(split, indent=1))

    repo, revision = FORECASTS
    listing = json.loads(fetch(f"{HUB}/api/datasets/{repo}/tree/{revision}/{FOLDER}"))
    files = {Path(f["path"]).stem: f for f in listing}
    half_of = {event_id: half for half, ids in split.items() for event_id in ids}
    if set(files) != set(half_of):
        raise SystemExit(f"question and forecast files disagree: {set(files) ^ set(half_of)}")

    def get(event_id: str) -> int:
        body = fetch(f"{HUB}/datasets/{repo}/resolve/{revision}/{files[event_id]['path']}")
        digest = hashlib.sha1(b"blob %d\0" % len(body) + body, usedforsecurity=False).hexdigest()
        if digest != files[event_id]["oid"]:
            raise SystemExit(f"checksum mismatch: {event_id}")
        target = DATA / half_of[event_id]
        target.mkdir(exist_ok=True)
        (target / f"{event_id}.json").write_bytes(body)
        return len(body)

    with ThreadPoolExecutor(8) as pool:
        total = sum(pool.map(get, files))
    print(f"{len(files)} files, {total / 1e6:.1f} MB, all checksums match")
    print({half: len(ids) for half, ids in split.items()})


if __name__ == "__main__":
    main()
