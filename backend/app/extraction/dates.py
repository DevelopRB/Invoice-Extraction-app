"""Date parsing that keeps purchase dates and dispatch dates apart."""

from __future__ import annotations

import re
from datetime import date

from dateutil import parser as date_parser

_DATE_RE = re.compile(
    r"""
    (?P<d>
        \d{1,2}[\/\-.]\d{1,2}[\/\-.]\d{2,4}
        |
        \d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]{3,9},?\s+\d{4}
        |
        [A-Za-z]{3,9}\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}
    )
    """,
    re.VERBOSE,
)


def parse_date(text: str, *, day_first: bool = True) -> date | None:
    if not text:
        return None
    match = _DATE_RE.search(text.strip())
    if not match:
        return None
    try:
        parsed = date_parser.parse(match.group("d"), dayfirst=day_first, fuzzy=False)
    except (ValueError, OverflowError):
        return None
    if parsed.year < 1990 or parsed.year > 2100:
        return None
    return parsed.date()
