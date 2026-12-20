"""GPT enrichment merge tests for @property_hunt.llm.extract."""

import json
from pathlib import Path

import pytest

from property_hunt.config import load_config
from property_hunt.llm import extract
from property_hunt.models import BillsIncluded, Furnished, Listing, ListingType, RawListing

CONFIG = load_config(Path(__file__).resolve().parents[1] / "config.example.toml")
RAW = RawListing(
    platform="spareroom",
    listing_type=ListingType.ROOM,
    source_url="https://example.com",
    url="https://example.com/1",
    title="Furnished room in Hackney £1200, bills included",
)


def _merge(monkeypatch: pytest.MonkeyPatch, reply: dict) -> Listing:
    """Merge a canned GPT reply into the heuristic baseline."""

    monkeypatch.setattr(extract, "response_text", lambda *args, **kwargs: json.dumps(reply))
    return extract.listing_from_raw(RAW, CONFIG, use_gpt=True)


def test_fields_gpt_omits_keep_their_heuristic_value(monkeypatch: pytest.MonkeyPatch) -> None:
    """A partial GPT reply should not reset bills or furnishing to Unknown."""

    listing = _merge(monkeypatch, {"title": "Room"})

    assert listing.bills_included == BillsIncluded.YES
    assert listing.furnished == Furnished.YES


def test_gpt_unknown_does_not_erase_a_known_value(monkeypatch: pytest.MonkeyPatch) -> None:
    """GPT is told to answer Unknown when unsure, which is not new information."""

    listing = _merge(monkeypatch, {"bills_included": "Unknown", "furnished": "unknown"})

    assert listing.bills_included == BillsIncluded.YES
    assert listing.furnished == Furnished.YES


def test_gpt_can_still_correct_a_value(monkeypatch: pytest.MonkeyPatch) -> None:
    """An explicit GPT answer should override the heuristic guess."""

    assert _merge(monkeypatch, {"bills_included": "No"}).bills_included == BillsIncluded.NO
