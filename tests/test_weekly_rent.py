"""Rent-period tests for @property_hunt.llm.extract heuristics."""

from pathlib import Path

import pytest

from property_hunt.config import load_config
from property_hunt.llm.extract import heuristic_listing
from property_hunt.models import ListingType, RawListing

CONFIG = load_config(Path(__file__).resolve().parents[1] / "config.example.toml")


def _price(*, title: str = "Studio", data: dict | None = None) -> int | None:
    """Return the monthly rent extracted from a raw listing."""

    raw = RawListing(
        platform="rightmove",
        listing_type=ListingType.STUDIO,
        source_url="https://example.com",
        url="https://example.com/1",
        title=title,
        data=data or {},
    )
    return heuristic_listing(raw, CONFIG).price_pcm


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ({"price": {"amount": 600, "frequency": "weekly"}}, 2600),
        ({"price": {"amount": 24000, "frequency": "yearly"}}, 2000),
        ({"price": {"amount": 1800, "frequency": "monthly"}}, 1800),
        ({"price": {"amount": 1800}}, 1800),
        ({"price": "£300 pw"}, 1300),
        ({"displayPrices": [{"displayPrice": "£300 pw"}]}, 1300),
        ({"displayPrices": [{"displayPrice": "£1,800 pcm"}, {"displayPrice": "£415 pw"}]}, 1800),
    ],
)
def test_structured_rent_is_monthly(data: dict, expected: int) -> None:
    """Structured prices should be converted using their own rent period."""

    assert _price(data=data) == expected


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Room £300 pw", 1300),
        ("Room £300pw", 1300),
        ("Room £300 per week", 1300),
        ("Room £1,200 pcm", 1200),
        ("Room £277 pw (£1,200 pcm)", 1200),
        ("Room £1,200", 1200),
        ("Room £1,200 plus bills of £150 a month", 1200),
        ("Room £1,200 plus cleaner £100 per week", 1200),
    ],
)
def test_text_rent_is_monthly(title: str, expected: int) -> None:
    """The first price is the rent, converted only if that price is weekly."""

    assert _price(title=title) == expected
