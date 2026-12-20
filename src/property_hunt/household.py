"""Household signals shared by @llm.extract and @scoring."""

from __future__ import annotations

import re
from collections.abc import Iterable

# "no students", "not suitable for students", "no smokers, pets or students", "third party".
# The lookahead keeps "No pets, students welcome" as a student signal.
_NOT_A_SIGNAL = re.compile(
    r"\b(?:no|not|non)[\s-]+"
    r"(?:a\s+|for\s+|suitable\s+for\s+|(?:[\w-]+(?:\s*[,/]\s*|\s+(?:or|and)\s+)){1,4})?"
    r"(?:students?|party)\b"
    r"(?!\s+(?:welcome|considered|can|accepted|ok))"
    r"|\bstudents?\s+(?:are\s+)?not\b"
    r"|\b(?:third|3rd)[\s-]party\b",
    flags=re.IGNORECASE,
)


def mentions_household(text: str, terms: Iterable[str]) -> bool:
    """Return whether text uses any term as a whole word without ruling it out."""

    remaining = _NOT_A_SIGNAL.sub(" ", text)
    pattern = "|".join(re.escape(term) for term in terms)
    return re.search(rf"\b(?:{pattern})s?\b", remaining, flags=re.IGNORECASE) is not None
