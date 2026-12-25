"""Spot page content that a plain HTTP read cannot see.

The resolution-source reader takes a page's HTML as served. It runs no scripts and opens
no embedded frames, so a chart, a table or an official total that arrives that way is
simply absent from the text, with nothing to say so. That is worse than a page that fails
to load. On the Colorado State storm page the per-storm rows are in the HTML and the
official season total is in a CSV that a script requests: a forecaster given the rows
alone added them up, got 355.6 against an official 342.0, and took a threshold of 350 as
already passed.

This module names what is missing, so that the reader can open the data files and warn
about the rest. It reports only strong signs: a script requesting a data file by name, an
embedded dashboard, and an empty element whose id says it holds a chart, a table or a
total. A page that builds itself from an external script without any of these is not caught.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import NamedTuple
from urllib.parse import quote, urljoin

_MAX_NAMED = 3
_MAX_URL_CHARS = 300
# Far more than any real page has. The page is untrusted and the scan runs in a thread that no
# time limit can stop, so it ends at this many addresses, repeats included, and ignores one
# longer than this.
_MAX_ADDRESSES = 200
_MAX_ADDRESS_CHARS = 2000

# A request call whose address is written out in full and ends in a data-file extension.
# `$` and braces are excluded from the address: it would be a template, not an address.
_DATA_FILE_REQUEST_RE = re.compile(
    r"""(?:
            \bfetch\s*\(
          | \.\s*(?:get|getJSON|csv|json|tsv|load|parse)\s*\(
          | \.\s*open\s*\(\s*["']GET["']\s*,
          | \b(?:url|csvURL|dataURL)\s*:
        )
        \s*["'`]([^"'`\s<>${}]{1,300}?\.(?:csv|tsv|json|xlsx?)(?:\?[^"'`\s<>${}]{0,200})?)["'`]""",
    re.VERBOSE | re.IGNORECASE,
)

# A `//` counts only at the start of a statement, and a `/*` only where code could start one.
# Missing a comment names a file too many; seeing one inside a string would hide a request.
_SCRIPT_COMMENT_RE = re.compile(r"(?:^|(?<=[;{}\n]))[ \t]*//[^\n]*|(?:^|(?<=[\s;{}(),]))/\*.*?(?:\*/|\Z)", re.DOTALL)
_UNSAFE_URL_CHAR_RE = re.compile(r"[^\w\-.~:/?#@!$&'()*+,;=%]", re.ASCII)

_DASHBOARD_MARKS = (
    "/apps/dashboards/",
    "/apps/opsdashboard/",
    "arcgis.com/",
    "tableau",
    "powerbi.com/",
    "datawrapper",
    "flourish.studio/",
    "infogram.com/",
    "lookerstudio.google.com/",
    "datastudio.google.com/",
    "docs.google.com/spreadsheets/",
    "shinyapps.io/",
    "ourworldindata.org/grapher/",
)

_SLOT_TAGS = frozenset({"div", "section", "figure", "canvas", "table", "tbody", "td"})
_ID_WORD_RE = re.compile(r"[A-Z]?[a-z]+|[A-Z]+")
_SLOT_WORD_RE = re.compile(r"(?:data|pie|bar|line)?(?:chart|graph|table)s?|(?:sub)?totals?")
_LOADING_RE = re.compile(r"(?:loading|please wait)\W*", re.IGNORECASE)


DATA_FILE = "data file"
REST_OF_DATA_FILE = "the rest of data file"
EMBEDDED_DASHBOARD = "embedded dashboard"
EMPTY_SLOT = "empty chart or table"


class UnreadItem(NamedTuple):
    """One piece of content that a page's served text leaves out."""

    kind: str  # one of the constants above
    name: str  # its address, or the id of the empty element


def _names_a_slot(element_id: str) -> bool:
    words = [word.lower() for word in _ID_WORD_RE.findall(element_id)]
    return "contents" not in words and any(_SLOT_WORD_RE.fullmatch(word) for word in words)


class _TooManyAddresses(Exception):
    pass


class _UnreadDataParser(HTMLParser):
    def __init__(self, page_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self._base_url = page_url
        self._base_declared = False
        self._script: list[str] | None = None
        # The chart, table or total just opened, until something is found inside it.
        self._open_slot: tuple[str, str] | None = None
        self._addresses = 0
        self.found: dict[UnreadItem, None] = {}  # used as an ordered set

    def _report(self, kind: str, name: str) -> None:
        self.found[UnreadItem(kind, name)] = None

    def _report_address(self, kind: str, address: str) -> None:
        self._report(kind, self._absolute(address))
        self._addresses += 1
        if self._addresses >= _MAX_ADDRESSES:
            raise _TooManyAddresses

    def _absolute(self, address: str) -> str:
        """The full address, with every character that an address cannot contain encoded.

        Text placed in an address then does not read as part of the warning, and the
        brackets that make `urljoin` fail are gone.
        """
        return urljoin(self._base_url, _UNSAFE_URL_CHAR_RE.sub(lambda match: quote(match.group()), address.strip()))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._open_slot = None
        values = dict(attrs)
        if tag == "script":
            self._script = []
        elif tag == "base" and not self._base_declared:  # browsers use the first one only
            self._base_declared = True
            self._base_url = self._absolute((values.get("href") or "")[:_MAX_ADDRESS_CHARS])
        elif tag == "iframe":
            address = values.get("src") or values.get("data-src") or ""
            if len(address) <= _MAX_ADDRESS_CHARS and any(mark in address.lower() for mark in _DASHBOARD_MARKS):
                self._report_address(EMBEDDED_DASHBOARD, address)
        elif tag in _SLOT_TAGS:
            element_id = values.get("id") or ""
            if re.fullmatch(r"[\w-]{1,60}", element_id) and _names_a_slot(element_id):
                self._open_slot = (tag, element_id)

    def handle_data(self, data: str) -> None:
        if self._script is not None:
            self._script.append(data)
        elif data.strip() and not _LOADING_RE.fullmatch(data.strip()):
            self._open_slot = None

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._script is not None:
            for match in _DATA_FILE_REQUEST_RE.finditer(_SCRIPT_COMMENT_RE.sub(" ", "".join(self._script))):
                self._report_address(DATA_FILE, match.group(1))
            self._script = None
        elif self._open_slot is not None and self._open_slot[0] == tag:
            self._report(EMPTY_SLOT, self._open_slot[1])
        self._open_slot = None


def find_unread_data(body: bytes, page_url: str) -> list[UnreadItem]:
    """Name the content of an HTML page that its served text leaves out.

    Returns the items in page order, or ``[]`` when there is no strong sign that anything
    is missing.
    """
    parser = _UnreadDataParser(page_url)
    try:
        parser.feed(body.decode("utf-8", errors="replace"))
        parser.close()
    except _TooManyAddresses:
        pass
    except (AssertionError, ValueError):
        # Markup the parser cannot follow: a character number thousands of digits long or, in
        # older Python 3.12 releases, an unknown `<![`. What was found before that point still
        # stands, and a warning must never cost the page itself.
        pass
    return list(parser.found)


def describe_unread_data(found: list[UnreadItem]) -> str:
    """The items in words, shortened to the first few of a long list, empty elements last."""
    ordered = sorted(found, key=lambda item: item.kind == EMPTY_SLOT)
    named = [f"{item.kind} {item.name[:_MAX_URL_CHARS]}" for item in ordered[:_MAX_NAMED]]
    extra = len(found) - _MAX_NAMED
    return "; ".join(named + ([f"{extra} more"] if extra > 0 else []))


def unread_data_warning(found: list[UnreadItem], *, below_data_file: bool = False) -> str:
    """One line telling a forecaster what the page's text leaves out, or ``""``.

    ``below_data_file`` is for a page whose data file is shown above the warning: an empty
    chart may be drawn from that very file.
    """
    if not found:
        return ""
    unless = ", unless the data file above gives it" if below_data_file else ""
    return (
        "[Warning: this page fills in some content with scripts or embedded frames, and that content is "
        f"missing from the text below: {describe_unread_data(found)}. The official total or the latest figure may be "
        f"part of it{unless}. Do not treat a number you add up from the rows below as the official one.]"
    )
