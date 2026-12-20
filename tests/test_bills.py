"""Bills-wording tests for @property_hunt.llm.extract heuristics."""

from pathlib import Path

import pytest

from property_hunt.config import load_config
from property_hunt.llm.extract import listing_from_raw
from property_hunt.models import BillsIncluded, Listing, ListingType, Priority, RawListing
from property_hunt.scoring import score_listing

CONFIG = load_config(Path(__file__).resolve().parents[1] / "config.example.toml")


def _listing(text: str) -> Listing:
    """Extract a room advert without GPT."""

    raw = RawListing(
        platform="spareroom",
        listing_type=ListingType.ROOM,
        source_url="https://example.com",
        url="https://example.com/1",
        title="Room in Hackney £1450 pcm",
        text=text,
    )
    return listing_from_raw(raw, CONFIG, use_gpt=False)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("No bills included", BillsIncluded.NO),
        ("Not all bills included", BillsIncluded.NO),
        ("Rent is £1450 not including bills", BillsIncluded.NO),
        ("Bills not included", BillsIncluded.NO),
        ("£1450 excluding bills", BillsIncluded.NO),
        ("Bills included", BillsIncluded.YES),
        ("No deposit, all bills included", BillsIncluded.YES),
        ("Parking not included, bills included", BillsIncluded.YES),
        ("£1450 including bills", BillsIncluded.YES),
        ("Close to the station", BillsIncluded.UNKNOWN),
    ],
)
def test_bills_wording(text: str, expected: BillsIncluded) -> None:
    """Only a negation of the bills themselves should count against them."""

    assert _listing(text).bills_included == expected


def test_no_bills_included_is_held_to_the_lower_budget() -> None:
    """The example config allows 1500 with bills but only 1300 without."""

    assert score_listing(_listing("Bills included"), CONFIG).priority == Priority.HIGH
    assert score_listing(_listing("No bills included"), CONFIG).priority == Priority.LOW
