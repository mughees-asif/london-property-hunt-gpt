"""Tests that OpenAI problems degrade one listing instead of ending the run."""

import logging
from pathlib import Path
from types import SimpleNamespace

import openai
import pytest

from property_hunt.config import load_config
from property_hunt.llm.extract import listing_from_raw
from property_hunt.llm.outreach import fallback_outreach, generate_outreach
from property_hunt.models import Listing, ListingType, RawListing

CONFIG = load_config(Path(__file__).resolve().parents[1] / "config.example.toml")
RAW = RawListing(
    platform="spareroom",
    listing_type=ListingType.ROOM,
    source_url="https://example.com",
    url="https://example.com/1",
    title="Room in Hackney £1200",
)
LISTING = Listing(
    title="Room",
    platform="spareroom",
    url="https://example.com/1",
    listing_type=ListingType.ROOM,
    area="Hackney",
)


def _fake_openai(monkeypatch: pytest.MonkeyPatch, outcome: str | Exception) -> None:
    """Replace the network client with one that replies or raises."""

    def create(**kwargs: object) -> SimpleNamespace:
        if isinstance(outcome, Exception):
            raise outcome
        return SimpleNamespace(output_text=outcome)

    client = SimpleNamespace(responses=SimpleNamespace(create=create))
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(openai, "OpenAI", lambda: client)


@pytest.mark.parametrize("reply", ["Sorry, no data.", '{"title": ', "[1, 2]"])
def test_unreadable_reply_falls_back_to_heuristics(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, reply: str
) -> None:
    """A malformed reply should keep the basic extraction and say so."""

    _fake_openai(monkeypatch, reply)

    with caplog.at_level(logging.WARNING):
        listing = listing_from_raw(RAW, CONFIG, use_gpt=True)

    assert listing.price_pcm == 1200
    assert "https://example.com/1" in caplog.text


def test_api_error_falls_back_to_heuristics(monkeypatch: pytest.MonkeyPatch) -> None:
    """An OpenAI outage should not lose the listing."""

    _fake_openai(monkeypatch, openai.OpenAIError("service unavailable"))

    assert listing_from_raw(RAW, CONFIG, use_gpt=True).price_pcm == 1200


def test_api_error_falls_back_to_template_outreach(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Outreach should use the template, and say so, when OpenAI fails."""

    _fake_openai(monkeypatch, openai.OpenAIError("service unavailable"))

    with caplog.at_level(logging.WARNING):
        message = generate_outreach(LISTING, CONFIG, use_gpt=True)

    assert message == fallback_outreach(LISTING, CONFIG)
    assert "https://example.com/1" in caplog.text


def test_empty_reply_is_not_sent_as_outreach(monkeypatch: pytest.MonkeyPatch) -> None:
    """An empty reply must not put a raw API object in a landlord message."""

    _fake_openai(monkeypatch, "")

    message = generate_outreach(LISTING, CONFIG, use_gpt=True)

    assert message == fallback_outreach(LISTING, CONFIG)
