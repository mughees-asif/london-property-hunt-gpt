"""Flatmate age parsing for @scoring."""

from __future__ import annotations

import re

_SPAN = r"\d{2}(?:\s*(?:-|–|to)\s*\d{2})?"
# "ages 22-24", "aged 45 to 50", "ages: 22, 24 and 31"
_LABELLED = re.compile(
    rf"\bage[ds]?\b:?\s*(?:between\s+)?({_SPAN}(?:\s*(?:,|&|and)\s*{_SPAN})*)\b", re.IGNORECASE
)
# "23 year old", "24yo", "25-30 y/o"
_SUFFIXED = re.compile(rf"\b({_SPAN})\s*(?:yo\b|y/o\b|(?:years?|yrs?)[\s-]old\b)", re.IGNORECASE)


def stated_age_ranges(text: str) -> list[tuple[int, int]]:
    """Return explicit ages in text as (youngest, oldest) pairs."""

    ranges: list[tuple[int, int]] = []
    for match in [*_LABELLED.finditer(text), *_SUFFIXED.finditer(text)]:
        for span in re.findall(_SPAN, match.group(1), flags=re.IGNORECASE):
            ages = [int(age) for age in re.findall(r"\d{2}", span)]
            ranges.append((min(ages), max(ages)))
    return ranges
