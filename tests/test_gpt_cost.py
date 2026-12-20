"""Tests that GPT is only paid for on listings that are new."""

import dataclasses
import json
from pathlib import Path

import pytest

from property_hunt.collectors import base
from property_hunt.config import AppConfig, SearchUrl, load_config
from property_hunt.llm import extract, outreach
from property_hunt.models import ListingType
from property_hunt.pipeline import RunResult, run_pipeline


def _page(*listing_ids: int) -> str:
    """Render a Zoopla-style results page."""

    items = [
        {"item": {"name": f"Studio {i}", "url": f"/to-rent/details/{i}", "description": "Flat"}}
        for i in listing_ids
    ]
    payload = json.dumps({"itemListElement": items})
    return f'<script type="application/ld+json">{payload}</script>'


def _config(tmp_path: Path, searches: int = 1) -> AppConfig:
    """Point the example config at a temp folder and Zoopla searches."""

    config = load_config(Path(__file__).resolve().parents[1] / "config.example.toml")
    paths = dataclasses.replace(
        config.paths,
        hunt_dir=tmp_path,
        tracker_path=tmp_path / "tracker.xlsx",
        outreach_dir=tmp_path / "outreach",
        run_dir=tmp_path / "runs",
        outbox_dir=tmp_path / "outbox",
    )
    search = SearchUrl("zoopla", ListingType.STUDIO, "https://www.zoopla.co.uk/to-rent/")
    return dataclasses.replace(config, paths=paths, search_urls=(search,) * searches)


@pytest.fixture
def gpt_urls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Record the listing URL of every paid extraction call."""

    calls: list[str] = []

    def reply(*args: object, user: str, **kwargs: object) -> str:
        calls.append(json.loads(user)["url"])
        return json.dumps({"area": "Hackney", "price_pcm": 1500})

    monkeypatch.setattr(extract, "response_text", reply)
    monkeypatch.setattr(outreach, "response_text", lambda *args, **kwargs: "Hello")
    return calls


def _run(config: AppConfig) -> RunResult:
    """Run the full workflow with GPT enabled."""

    return run_pipeline(config, use_browser=False, use_gpt=True, dry_run=False, send_email=False)


def test_second_run_only_pays_for_new_listings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, gpt_urls: list[str]
) -> None:
    """Listings already in the tracker should be counted but not re-extracted."""

    config = _config(tmp_path)
    monkeypatch.setattr(base, "fetch_html", lambda *args, **kwargs: _page(1, 2))
    _run(config)
    gpt_urls.clear()
    monkeypatch.setattr(base, "fetch_html", lambda *args, **kwargs: _page(1, 2, 3))

    result = _run(config)

    assert gpt_urls == ["https://www.zoopla.co.uk/to-rent/details/3"]
    assert (result.added_count, result.duplicate_count) == (1, 2)


def test_listing_in_two_searches_is_extracted_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, gpt_urls: list[str]
) -> None:
    """Overlapping searches should not double the bill."""

    monkeypatch.setattr(base, "fetch_html", lambda *args, **kwargs: _page(1))

    result = _run(_config(tmp_path, searches=2))

    assert gpt_urls == ["https://www.zoopla.co.uk/to-rent/details/1"]
    assert (result.added_count, result.duplicate_count) == (1, 1)
