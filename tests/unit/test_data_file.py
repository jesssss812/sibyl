"""How a data file that a page loads is shortened for the briefing."""

from __future__ import annotations

import json
import time

import pytest

from sibyl.research.data_file import excerpt_data_file

CSV_URL = "https://storms.example.edu/data/total.csv"
JSON_URL = "https://health.example.gov/data/cases.json?v=2"


def _season_csv(observed_until: int, days: int = 365, blank: str = "") -> str:
    """The storm page's file: a row for every day of the year, blank where not yet observed."""
    rows = [f"day {d},{d / 2 if d <= observed_until else blank},{d / 4}" for d in range(1, days + 1)]
    return "\n".join(["Date,Observed,Climatology", *rows]) + "\n"


def test_a_short_file_is_shown_whole():
    raw = "Date,Observed\n1-Oct,274.5\n2-Oct,279.7\n"
    excerpt = excerpt_data_file(raw, CSV_URL, 1500)
    assert excerpt is not None
    assert excerpt.shown == "shown in full"
    assert excerpt.whole
    assert excerpt.text == raw.strip()


@pytest.mark.parametrize("blank", ["", " ", "NA", "#N/A", "NaN", "null", "-", "—", ".", "..", "***", "TBD", "\\N"])
def test_the_latest_observed_row_is_shown_when_later_rows_are_still_blank(blank: str):
    excerpt = excerpt_data_file(_season_csv(observed_until=300, blank=blank), CSV_URL, 1500)
    assert excerpt is not None
    lines = excerpt.text.splitlines()
    assert lines[0] == "Date,Observed,Climatology"
    assert "day 1,0.5,0.25" in lines
    # The figure the page would show as its total, and the start and end of the blank stretch.
    assert "day 300,150.0,75.0" in lines
    assert f"day 365,{blank},91.25" in lines
    assert "day 200,100.0,50.0" not in lines
    assert "365 rows" in excerpt.shown
    assert not excerpt.whole


def test_left_out_rows_are_counted_where_they_were():
    excerpt = excerpt_data_file(_season_csv(observed_until=300), CSV_URL, 1500)
    assert excerpt is not None
    shown, left_out = 0, 0
    for line in excerpt.text.splitlines()[1:]:
        if line.startswith("["):
            left_out += int(line.strip("[]").split()[0])
        else:
            shown += 1
    assert left_out > 0
    assert shown + left_out == 365


def test_the_first_rows_are_shown_for_a_file_that_lists_the_newest_first():
    rows = [f"2026-10-{d:02d},{d * 10}" for d in range(31, 0, -1)] * 10
    excerpt = excerpt_data_file("\n".join(["date,value", *rows]), CSV_URL, 400)
    assert excerpt is not None
    assert excerpt.text.splitlines()[1] == "2026-10-31,310"


def test_the_newest_figure_is_shown_when_a_newest_first_file_starts_with_blank_days():
    rows = [f"day {d},{d if d <= 300 else ''}" for d in range(365, 0, -1)]
    excerpt = excerpt_data_file("\n".join(["date,value", *rows]), CSV_URL, 400)
    assert excerpt is not None
    assert "day 300,300" in excerpt.text.splitlines()


def test_a_header_that_starts_with_a_number_sign_is_not_a_comment():
    raw = "#,Storm,ACE\n" + "\n".join(f"{n},Storm {n},{n / 2}" for n in range(1, 300))
    excerpt = excerpt_data_file(raw, CSV_URL, 400)
    assert excerpt is not None
    assert excerpt.text.splitlines()[0] == "#,Storm,ACE"


def test_indented_json_that_fits_once_compact_is_shown_in_full():
    records = [{"date": n, "value": n * 2} for n in range(25)]
    raw = json.dumps(records, indent=8)
    excerpt = excerpt_data_file(raw, JSON_URL, 1500)
    assert len(raw) > 1500
    assert excerpt is not None
    assert json.loads(excerpt.text) == records
    assert (excerpt.shown, excerpt.whole) == ("shown in full", True)


def test_a_footer_does_not_hide_that_the_file_is_only_partly_shown():
    # Its digits make the footer the last row with a figure, so the latest day is lost. No rule
    # covers every layout, which is why a shortened file never counts as read.
    excerpt = excerpt_data_file(_season_csv(observed_until=300) + "Average,171.2,45.7\n", CSV_URL, 400)
    assert excerpt is not None
    assert "day 300,150.0,75.0" not in excerpt.text
    assert not excerpt.whole


def test_comment_lines_above_the_header_are_left_out_and_counted():
    raw = "# Mauna Loa CO2, updated 5 Dec 2026\n" * 35 + _season_csv(observed_until=300)
    excerpt = excerpt_data_file(raw, CSV_URL, 1500)
    assert excerpt is not None
    lines = excerpt.text.splitlines()
    assert lines[:2] == ["[35 comment lines left out]", "Date,Observed,Climatology"]
    assert "day 300,150.0,75.0" in lines


@pytest.mark.parametrize(
    ("url", "raw", "expected"),
    [
        ("https://a.example/x.tsv", "day\tcases\n1\t\n2\t9", "2\t9"),
        (CSV_URL, "Tag;Wert\n1;0,5\n2;0,7", "2;0,7"),
        (CSV_URL, "day\tcases\n1\t\n2\t9", "2\t9"),
        (CSV_URL, "day|cases\n1|\n2|9", "2|9"),
        (CSV_URL, '\ufeffplace,cases\n"Lima, Peru",4', '"Lima, Peru",4'),
    ],
)
def test_other_separators_and_quoted_cells_survive_shortening(url: str, raw: str, expected: str):
    header, *rows = raw.split("\n")
    long = "\n".join([header, *[rows[0]] * 400, rows[-1]])
    excerpt = excerpt_data_file(long, url, 400)
    assert excerpt is not None
    assert excerpt.text.splitlines()[0] == header.lstrip("\ufeff")
    assert excerpt.text.splitlines()[-1] == expected


@pytest.mark.parametrize("raw", ["\tcases\tdeaths\n2026-10-01\t5\t1", "\ufeff\tcases\tdeaths\n2026-10-01\t5\t1\r\n"])
def test_an_unnamed_first_column_keeps_its_place(raw: str):
    # pandas writes its row labels this way. Losing the tab would read 5 cases as 5 deaths.
    excerpt = excerpt_data_file(raw, "https://a.example/x.tsv", 1500)
    assert excerpt is not None
    assert excerpt.text == "\tcases\tdeaths\n2026-10-01\t5\t1"


def test_a_footer_in_words_does_not_displace_the_latest_figure():
    raw = _season_csv(observed_until=300) + "Source: example agency, Tropical Weather Office, preliminary\n"
    excerpt = excerpt_data_file(raw, CSV_URL, 1500)
    assert excerpt is not None
    assert "day 300,150.0,75.0" in excerpt.text.splitlines()


def test_a_small_json_object_is_shown_whole():
    raw = '{"lastUpdated": "December 17, 2026", "total_cases": ["9,210"]}'
    excerpt = excerpt_data_file(raw, JSON_URL, 1500)
    assert excerpt is not None
    assert excerpt.text == raw


def test_a_large_json_object_keeps_its_totals_and_the_ends_of_its_lists():
    raw = json.dumps(
        {
            "season": 2026,
            "days": [f"day {d}" for d in range(400)],
            "basins": {"east": {"observed": list(range(1000, 1400))}},
            "rows_html": "<li>" * 500,
            "n_storms": 94,
        },
        indent=2,
    )
    excerpt = excerpt_data_file(raw, JSON_URL, 1500)
    assert excerpt is not None
    shown = json.loads(excerpt.text)
    assert (shown["season"], shown["n_storms"]) == (2026, 94)
    assert (shown["days"][0], shown["days"][5], shown["days"][-1]) == ("day 0", "[390 left out]", "day 399")
    assert shown["basins"]["east"]["observed"][-1] == 1399
    # Both ends, because the newest of a text's rows can be the last.
    assert shown["rows_html"].startswith("<li>")
    assert shown["rows_html"].endswith("[1800 characters left out] " + "<li>" * 25)
    assert f"{len(raw):,} characters" in excerpt.shown


def test_a_long_json_list_shows_its_first_and_last_entries():
    raw = json.dumps([{"date": d, "value": d * 2} for d in range(500)])
    excerpt = excerpt_data_file(raw, JSON_URL, 400)
    assert excerpt is not None
    shown = json.loads(excerpt.text)
    assert shown[0] == {"date": 0, "value": 0}
    assert shown[-1] == {"date": 499, "value": 998}
    assert len(shown) - 1 + int(shown[len(shown) // 2].strip("[]").split()[0]) == 500


@pytest.mark.parametrize(
    "parsed",
    [
        {"observed": [d / 2 if d <= 300 else None for d in range(1, 366)]},
        [{"day": d, "observed": d / 2 if d <= 300 else None} for d in range(1, 366)],
        [[d, d / 2 if d <= 300 else "NA"] for d in range(1, 366)],
        {f"day {d}": d / 2 if d <= 300 else None for d in range(1, 366)},
        {f"day {d}": {"observed": d / 2 if d <= 300 else None, "normal": 1} for d in range(1, 366)},
        {
            "type": "FeatureCollection",
            "features": [
                {"properties": {"day": d, "ace": d / 2 if d <= 300 else None}, "geometry": None} for d in range(1, 366)
            ],
        },
    ],
    ids=["column", "records", "rows", "keyed by day", "records keyed by day", "GeoJSON"],
)
def test_json_shows_its_latest_figure_in_every_common_layout(parsed: object):
    excerpt = excerpt_data_file(json.dumps(parsed), JSON_URL, 1500)
    assert excerpt is not None
    assert "150.0" in excerpt.text  # day 300, the last one observed
    assert "left out" in excerpt.text
    assert "100.0" not in excerpt.text  # day 200
    json.loads(excerpt.text)


def test_gaps_of_equal_size_in_a_long_object_are_both_counted():
    values = {f"d{d}": {"a": 1 if d <= 40 else None, "b": 1} for d in range(81)}
    excerpt = excerpt_data_file(json.dumps(values), JSON_URL, 300)
    assert excerpt is not None
    shown = json.loads(excerpt.text)
    gaps = [int(value.strip("[]").split()[0]) for key, value in shown.items() if key.startswith("[gap")]
    assert len(gaps) == 2
    assert sum(gaps) + len(shown) - len(gaps) == 81


def test_dates_and_figures_in_parallel_lists_are_cut_at_the_same_places():
    raw = json.dumps({"dates": [f"day {d}" for d in range(1, 366)], "observed": [d / 2 for d in range(1, 301)]})
    excerpt = excerpt_data_file(raw, JSON_URL, 1500)
    assert excerpt is not None
    shown = json.loads(excerpt.text)
    # Were each list cut on its own, 150.0 would sit across from day 365.
    assert shown["dates"].index("day 300") == shown["observed"].index(150.0)


def test_a_row_keeps_every_cell_however_far_the_file_is_shortened():
    raw = json.dumps([[f"id{n}", *["x"] * 5, n / 2, *["x"] * 5] for n in range(300)])
    excerpt = excerpt_data_file(raw, JSON_URL, 400)
    assert excerpt is not None
    assert json.loads(excerpt.text)[-1] == ["id299", *["x"] * 5, 149.5, *["x"] * 5]


def test_a_record_with_many_named_fields_keeps_them_all():
    raw = json.dumps({"total_cases": 342, **{f"field {k}": "x" * 90 for k in range(25)}}, indent=8)
    excerpt = excerpt_data_file(raw, JSON_URL, len(raw) - 1)
    assert excerpt is not None
    assert len(json.loads(excerpt.text)) == 26


def test_half_of_a_two_part_character_does_not_reach_the_text():
    # A post cut off in the middle of an emoji. As is, the research archive could not be written.
    raw = '{"last_post": "Total is 342 \\ud83d", "days": ' + json.dumps(list(range(900))) + "}"
    excerpt = excerpt_data_file(raw, JSON_URL, 1500)
    assert excerpt is not None
    assert "Total is 342 ?" in excerpt.text
    excerpt.text.encode("utf-8")


@pytest.mark.parametrize("cap", [200, 400, 1500])
@pytest.mark.parametrize(
    ("url", "raw"),
    [
        (CSV_URL, _season_csv(observed_until=300)),
        (CSV_URL, "\n".join([",".join(f"column {c}" for c in range(60))] * 300)),
        # Every column stops at a different row.
        (CSV_URL, "\n".join(",".join("7" if r < c * 9 else "" for c in range(1, 40)) for r in range(400))),
        (CSV_URL, "x" * 5000),
        (JSON_URL, json.dumps([{"text": "y" * 900}] * 50)),
        (JSON_URL, json.dumps([[[[1] * 50] * 50] * 9] * 9)),
    ],
)
def test_a_file_too_long_to_show_with_its_latest_figures_gives_nothing(url: str, raw: str, cap: int):
    excerpt = excerpt_data_file(raw, url, cap)
    assert excerpt is None or (0 < len(excerpt.text) <= cap and "left out" in excerpt.text and not excerpt.whole)
    if raw == "x" * 5000:
        assert excerpt is None


@pytest.mark.parametrize(
    ("url", "raw"),
    [
        (CSV_URL, "  \n"),
        (CSV_URL, "Rate limit exceeded"),
        (JSON_URL, '{"error": "rate limit"}'),
        (JSON_URL, "<html>not found</html>"),
        (CSV_URL, "\n <!DOCTYPE html><p>not found</p>"),
        (CSV_URL, "a,b\n\0\0\0,1"),
        (JSON_URL, '{"total": 342'),
        (JSON_URL, "[" * 100_000),
        (CSV_URL, "a,b\n" + "9" * 200_000 + ",1"),  # a cell longer than the csv module reads
        (CSV_URL, "# only a comment\n" * 400),
        ("https://a.example/book.xlsx", "PK\x03\x04"),
    ],
)
def test_a_file_that_is_not_readable_data_gives_nothing(url: str, raw: str):
    assert excerpt_data_file(raw, url, 1500) is None


@pytest.mark.parametrize(
    ("url", "raw"),
    [
        (CSV_URL, "1\n" * 300_000),
        (JSON_URL, "[" + "0," * 31 + ("[" + "0," * 31) * 300 + "[" + "1," * 300_000 + "1]" + "]" * 301),
    ],
    ids=["many short rows", "a long list deep inside others"],
)
def test_a_hostile_file_is_shortened_quickly(url: str, raw: str):
    # This too runs in a thread that no time limit can stop.
    started = time.process_time()
    excerpt_data_file(raw, url, 1500)
    assert time.process_time() - started < 10
