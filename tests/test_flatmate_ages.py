"""Flatmate-age tests for @property_hunt.scoring. The example config prefers 28-40."""

import re
from pathlib import Path

import pytest

from property_hunt.config import load_config
from property_hunt.models import Listing, ListingType, Priority
from property_hunt.scoring import score_listing

EXAMPLE = Path(__file__).resolve().parents[1] / "config.example.toml"


def _score(flatmates: str) -> Listing:
    """Score an otherwise ideal room with the given household description."""

    listing = Listing(
        title="Room",
        platform="spareroom",
        url="https://example.com/a",
        listing_type=ListingType.ROOM,
        area="Hackney",
        price_pcm=1200,
        bed_count=3,
        flatmates=flatmates,
    )
    return score_listing(listing, load_config(EXAMPLE))


@pytest.mark.parametrize(
    "flatmates",
    ["2 flatmates, ages 22-24", "Aged 45 to 50", "One 23 year old", "Ages: 22, 24", "24yo nurse"],
)
def test_households_outside_the_age_range_are_not_high(flatmates: str) -> None:
    """A clear age mismatch should drop the listing to Medium with a reason."""

    scored = _score(flatmates)

    assert scored.priority == Priority.MEDIUM
    assert "age" in scored.notes.lower()


@pytest.mark.parametrize(
    "flatmates",
    [
        "",
        "2 professionals",
        "Ages 29-33",
        "Ages 26-35",
        "Ages: 24, 31",
        "In their 30s",
        "Lived here 18 months, 10-15 min to station",
    ],
)
def test_matching_or_unstated_ages_stay_high(flatmates: str) -> None:
    """Overlapping ranges count as a match, and other numbers are not ages."""

    assert _score(flatmates).priority == Priority.HIGH


def test_work_postcode_is_optional(tmp_path: Path) -> None:
    """Nothing uses the postcode yet, so it should not be required."""

    path = tmp_path / "config.toml"
    path.write_text(
        re.sub(r"work_postcode = .*\n", "", EXAMPLE.read_text(encoding="utf-8")), encoding="utf-8"
    )

    assert load_config(path).profile.work_postcode == ""
