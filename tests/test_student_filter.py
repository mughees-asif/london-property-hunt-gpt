"""Household-filter tests for @property_hunt.scoring."""

from pathlib import Path

import pytest

from property_hunt.config import load_config
from property_hunt.llm.extract import listing_from_raw
from property_hunt.models import ListingType, Priority, RawListing
from property_hunt.scoring import score_listing

CONFIG = load_config(Path(__file__).resolve().parents[1] / "config.example.toml")


def _priority(text: str, data: dict | None = None) -> Priority:
    """Run one room advert through heuristic extraction and scoring."""

    raw = RawListing(
        platform="spareroom",
        listing_type=ListingType.ROOM,
        source_url="https://example.com",
        url="https://example.com/1",
        title=f"Room in Hackney £1200. {text}",
        text=text,
        data=data or {},
    )
    return score_listing(listing_from_raw(raw, CONFIG, use_gpt=False), CONFIG).priority


@pytest.mark.parametrize(
    "text",
    [
        "Professional household, no students",
        "Sorry, no smokers, pets or students",
        "Not suitable for students",
        "Non-student household",
        "Students not accepted",
        "No third party fees",
        "Quiet house, no parties",
        "We are not a party house",
    ],
)
def test_unrelated_or_negated_words_do_not_skip(text: str) -> None:
    """Adverts that rule students out are what the filter is looking for."""

    assert _priority(text) == Priority.HIGH


@pytest.mark.parametrize(
    "text",
    [
        "Student house near campus",
        "Students welcome",
        "No deposit, students welcome",
        "No pets, students welcome",
        "Room Only. Students Can Enquire",
        "No pets. Flatmates are students",
    ],
)
def test_student_households_are_still_skipped(text: str) -> None:
    """Real student signals should keep skipping the listing."""

    assert _priority(text) == Priority.SKIP


def test_false_student_flag_in_portal_data_is_not_a_signal() -> None:
    """A JSON key named 'students' says nothing about the household."""

    assert _priority("Lovely room", {"students": False}) == Priority.HIGH


@pytest.mark.parametrize("flatmates", ["Ages 18-25", "Under 25s", "Party house"])
def test_young_household_terms_in_flatmates_still_skip(flatmates: str) -> None:
    """Terms that arrive through GPT's flatmates field should still count."""

    raw = RawListing(
        platform="spareroom",
        listing_type=ListingType.ROOM,
        source_url="https://example.com",
        url="https://example.com/1",
        title="Room in Hackney £1200",
    )
    listing = listing_from_raw(raw, CONFIG, use_gpt=False)
    listing.flatmates = flatmates

    assert score_listing(listing, CONFIG).priority == Priority.SKIP


def test_party_in_the_advert_body_is_not_a_signal() -> None:
    """Only titles and household descriptions are checked for parties."""

    raw = RawListing(
        platform="spareroom",
        listing_type=ListingType.ROOM,
        source_url="https://example.com",
        url="https://example.com/1",
        title="Room in Hackney £1200",
        text="We enjoy the odd dinner party",
    )
    listing = score_listing(listing_from_raw(raw, CONFIG, use_gpt=False), CONFIG)

    assert listing.priority == Priority.HIGH
