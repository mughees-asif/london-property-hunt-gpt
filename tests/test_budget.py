"""Bills-aware budget tests for @property_hunt.config and @property_hunt.scoring."""

import re
from pathlib import Path

import pytest

from property_hunt.config import load_config
from property_hunt.models import BillsIncluded, Listing, ListingType, Priority
from property_hunt.scoring import score_listing

EXAMPLE = Path(__file__).resolve().parents[1] / "config.example.toml"


def _priority(price: int, bills: BillsIncluded) -> Priority:
    """Score an otherwise ideal room at the given rent."""

    listing = Listing(
        title="Room",
        platform="spareroom",
        url="https://example.com/a",
        listing_type=ListingType.ROOM,
        area="Hackney",
        price_pcm=price,
        bills_included=bills,
        bed_count=3,
    )
    return score_listing(listing, load_config(EXAMPLE)).priority


def test_rent_without_bills_gets_a_lower_budget_than_rent_with_bills() -> None:
    """The same rent is affordable with bills included but not without."""

    assert _priority(1450, BillsIncluded.YES) == Priority.HIGH
    assert _priority(1450, BillsIncluded.NO) == Priority.LOW


def test_config_rejects_a_higher_budget_without_bills(tmp_path: Path) -> None:
    """Swapped budgets should fail loudly instead of ranking listings backwards."""

    text = re.sub(
        r"room_budget_no_bills = \d+",
        "room_budget_no_bills = 1700",
        EXAMPLE.read_text(encoding="utf-8"),
    )
    path = tmp_path / "config.toml"
    path.write_text(text, encoding="utf-8")

    with pytest.raises(ValueError, match="room_budget_no_bills"):
        load_config(path)
