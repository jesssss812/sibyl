"""Shorten a data file that a web page loads, aiming to keep its latest figures.

A data file behind a chart is often long and in date order, so its first characters are
its oldest rows. Its last rows can mislead too: the Colorado State storm page's file has a
row for every day of the year, and the days still to come leave the official figure blank.
A long table is therefore cut down to its header, its first rows, and the rows where each
column's figures start and stop. JSON keeps its shape, and its long lists and objects are
cut the same way.

No rule finds the figure that matters in every layout: a file can be grouped by place, end
in a footer, or mark missing days with -999. So an excerpt says whether it is the whole
file, and the reader treats a shortened one as still partly unread.
"""

from __future__ import annotations

import csv
import io
import json
import re
from collections.abc import Iterable, Iterator
from typing import Any, NamedTuple
from urllib.parse import urlparse

TABLE_EXTENSIONS = (".csv", ".tsv")
READABLE_EXTENSIONS = (*TABLE_EXTENSIONS, ".json")

# How many entries to keep at each place where figures start or stop. The first that fits is used.
_KEEP_COUNTS = (5, 3, 1)
# A JSON list or object with more entries than this is a series, not a record, and may be cut.
_MAX_RECORD_ENTRIES = 30
_MAX_JSON_TEXT_CHARS = 200
# How deep into an entry to look for figures.
_MAX_DEPTH = 4
_DIGIT_RE = re.compile(r"\d")
_COMMENT_LINE_RE = re.compile(r"#(?![,;\t|])")  # not a header whose first column is "#"


class Excerpt(NamedTuple):
    text: str
    shown: str  # which part of the file ``text`` is, in words
    whole: bool


class _Bounds(NamedTuple):
    starts: set[int]
    ends: set[int]


def _figures(entry: Any, depth: int = _MAX_DEPTH) -> Iterator[tuple[Any, ...]]:
    """The path to each figure in ``entry``: a number, or text with a digit in it.

    Files write "no figure yet" in too many ways to list (NA, #N/A, .., TBD), but hardly
    any of them contains a digit. A series inside an entry counts as one figure, which keeps
    the time taken in proportion to the file's size, whatever its nesting.
    """
    if isinstance(entry, (dict, list)):
        if depth == 0 or (depth < _MAX_DEPTH and len(entry) > _MAX_RECORD_ENTRIES):
            if entry:
                yield ()
            return
        for key, value in entry.items() if isinstance(entry, dict) else enumerate(entry):
            for path in _figures(value, depth - 1):
                yield (key, *path)
    elif isinstance(entry, str):
        if _DIGIT_RE.search(entry):
            yield ()
    elif entry is not None and not isinstance(entry, bool):
        yield ()


def _figure_bounds(entries: Iterable[Any]) -> _Bounds:
    """Where the figures of each column start and stop.

    An entry is a table row, or an entry of a JSON list or object. Each path within an
    entry is a column.
    """
    first: dict[tuple[Any, ...], int] = {}
    last: dict[tuple[Any, ...], int] = {}
    for index, entry in enumerate(entries):
        for column in _figures(entry):
            first.setdefault(column, index)
            last[column] = index
    return _Bounds(set(first.values()), set(last.values()))


def _keep(length: int, bounds: _Bounds, count: int) -> Iterator[tuple[int, int | None]]:
    """The first ``count`` positions, and ``count`` from each start and up to each end.

    Yields ``(0, position)`` for a position to keep and ``(n, None)`` where ``n`` are left out.
    """
    kept = set(range(count))
    for start in bounds.starts:
        kept.update(range(start, start + count))
    for end in bounds.ends:
        kept.update(range(max(0, end - count + 1), end + 1))
    previous = -1
    for position in sorted(position for position in kept if position < length):
        if position > previous + 1:
            yield position - previous - 1, None
        yield 0, position
        previous = position
    if previous < length - 1:
        yield length - 1 - previous, None


def _delimiter(line: str, path: str) -> str:
    return "\t" if path.endswith(".tsv") else max(",;\t|", key=line.count)


def _row_text(row: list[str], delimiter: str) -> str:
    out = io.StringIO()
    csv.writer(out, delimiter=delimiter, lineterminator="").writerow(row)
    return " ".join(out.getvalue().splitlines())


def _shorten_table(raw: str, path: str, cap: int) -> Excerpt | None:
    lines = raw.splitlines(keepends=True)
    n_comments = next((n for n, line in enumerate(lines) if not _COMMENT_LINE_RE.match(line)), len(lines))
    table = "".join(lines[n_comments:])
    delimiter = _delimiter(table.partition("\n")[0], path)
    rows = [row for row in csv.reader(io.StringIO(table), delimiter=delimiter) if any(cell.strip() for cell in row)]
    if not rows:
        return None
    header, body = rows[0], rows[1:]
    top = [f"[{n_comments} comment lines left out]"] if n_comments else []
    top.append(_row_text(header, delimiter))
    bounds = _figure_bounds(body)
    for count in _KEEP_COUNTS:
        shown = [
            _row_text(body[position], delimiter) if position is not None else f"[{left_out} left out]"
            for left_out, position in _keep(len(body), bounds, count)
        ]
        text = "\n".join(top + shown)
        if len(text) <= cap:
            described = (
                f"{len(body):,} rows, shortened to the first ones and those where a column's figures start or stop"
            )
            return Excerpt(text, described, whole=False)
    return None


def _shorten_value(value: Any, count: int, bounds: _Bounds | None = None) -> Any:
    """``value`` with the middle of each long list, object and text left out.

    ``bounds`` replaces a list's own, for lists that run in parallel.
    """
    if isinstance(value, str) and len(value) > _MAX_JSON_TEXT_CHARS:
        half = _MAX_JSON_TEXT_CHARS // 2
        return f"{value[:half]} [{len(value) - 2 * half} characters left out] {value[-half:]}"
    if not isinstance(value, (dict, list)):
        return value
    if len(value) <= _MAX_RECORD_ENTRIES:
        if isinstance(value, list):
            return [_shorten_value(entry, count) for entry in value]
        # Dates in one list and figures in another only make sense cut at the same positions.
        series = [entry for entry in value.values() if isinstance(entry, list) and len(entry) > _MAX_RECORD_ENTRIES]
        each = [_figure_bounds(entry) for entry in series]
        shared = _Bounds(set().union(*(b.starts for b in each)), set().union(*(b.ends for b in each)))
        return {
            key: _shorten_value(entry, count, shared if isinstance(entry, list) else None)
            for key, entry in value.items()
        }
    if isinstance(value, list):
        return [
            _shorten_value(value[position], count) if position is not None else f"[{left_out} left out]"
            for left_out, position in _keep(len(value), bounds or _figure_bounds(value), count)
        ]
    keys = list(value)
    shortened: dict[str, Any] = {}
    for left_out, position in _keep(len(keys), _figure_bounds(value.values()), count):
        if position is None:
            # Numbered, because two gaps of one size would otherwise share a key.
            shortened[f"[gap {len(shortened)}]"] = f"[{left_out} left out]"
        else:
            shortened[keys[position]] = _shorten_value(value[keys[position]], count)
    return shortened


def _shorten_json(parsed: Any, length: int, cap: int) -> Excerpt | None:
    compact = json.dumps(parsed, ensure_ascii=False)
    if len(compact) <= cap:
        return Excerpt(compact, "shown in full", whole=True)
    for count in _KEEP_COUNTS:
        text = json.dumps(_shorten_value(parsed, count), ensure_ascii=False)
        if len(text) <= cap:
            described = f"{length:,} characters, with the middle of each long list, object or text left out"
            return Excerpt(text, described, whole=False)
    return None


def excerpt_data_file(raw: str, url: str, cap: int) -> Excerpt | None:
    """At most ``cap`` characters of the CSV, TSV or JSON file at ``url``.

    Returns None when the file holds no figures, is not one of those types, cannot be
    parsed, or cannot be shortened to ``cap``. Its first characters alone would pass off old
    figures as the latest.
    """
    # Not a plain strip(): a table whose first header cell is empty can start with a tab.
    raw = raw.lstrip("\ufeff").strip("\r\n")
    path = urlparse(url).path.lower()
    if not path.endswith(READABLE_EXTENSIONS):
        return None
    # An error message, an error page or a binary file can come under a data file's name.
    if not _DIGIT_RE.search(raw) or raw.lstrip().startswith("<") or "\0" in raw:
        return None
    is_json = path.endswith(".json")
    try:
        parsed = json.loads(raw) if is_json else None
        if len(raw) <= cap:
            return Excerpt(raw, "shown in full", whole=True)
        excerpt = _shorten_json(parsed, len(raw), cap) if is_json else _shorten_table(raw, path, cap)
    except (ValueError, csv.Error, RecursionError):
        return None
    if excerpt is None:
        return None
    # JSON can spell out half of a two-part character, which no later step could encode.
    return excerpt._replace(text=excerpt.text.encode("utf-8", errors="replace").decode("utf-8"))
