"""Outreach file tests for @property_hunt.llm.outreach."""

import dataclasses
from pathlib import Path

from property_hunt.config import AppConfig, load_config
from property_hunt.llm.outreach import save_outreach_files
from property_hunt.models import Listing, ListingType, Priority


def _config(tmp_path: Path) -> AppConfig:
    """Write outreach into a temp folder."""

    config = load_config(Path(__file__).resolve().parents[1] / "config.example.toml")
    return dataclasses.replace(
        config, paths=dataclasses.replace(config.paths, outreach_dir=tmp_path)
    )


def _listing(url: str, price: int, title: str = "Room to rent") -> Listing:
    """Build a high-priority listing."""

    return Listing(
        title=title,
        platform="spareroom",
        url=url,
        listing_type=ListingType.ROOM,
        area="Hackney",
        price_pcm=price,
        priority=Priority.HIGH,
    )


def test_listings_with_the_same_title_get_separate_files(tmp_path: Path) -> None:
    """Generic titles are common, so each listing needs its own file."""

    listings = [_listing("https://example.com/1", 1100), _listing("https://example.com/2", 1200)]

    count = save_outreach_files(listings, _config(tmp_path), use_gpt=False)

    messages = sorted(path.read_text(encoding="utf-8") for path in tmp_path.glob("*.txt"))
    assert count == len(messages) == 2
    assert "1100" in messages[0]
    assert "1200" in messages[1]


def test_long_titles_still_get_separate_files(tmp_path: Path) -> None:
    """Shortening a long title must not cut off what makes the name unique."""

    title = "Spacious double room " * 10
    listings = [
        _listing("https://example.com/1", 1100, title),
        _listing("https://example.com/2", 1200, title),
    ]

    save_outreach_files(listings, _config(tmp_path), use_gpt=False)

    assert len(list(tmp_path.glob("*.txt"))) == 2


def test_rewriting_one_listing_reuses_its_file(tmp_path: Path) -> None:
    """The name should be stable so repeated runs do not pile up copies."""

    config = _config(tmp_path)
    save_outreach_files([_listing("https://example.com/1", 1100)], config, use_gpt=False)
    save_outreach_files([_listing("https://example.com/1", 1150)], config, use_gpt=False)

    assert len(list(tmp_path.glob("*.txt"))) == 1
