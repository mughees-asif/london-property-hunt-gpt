"""Recovery test for a run that dies while writing outreach."""

import dataclasses
import json
from pathlib import Path

import pytest

from property_hunt.collectors import base
from property_hunt.config import AppConfig, SearchUrl, load_config
from property_hunt.llm import outreach
from property_hunt.models import ListingType
from property_hunt.pipeline import RunResult, run_pipeline

PAYLOAD = json.dumps(
    {
        "itemListElement": [
            {
                "item": {
                    "name": "Studio in Hackney",
                    "url": "/to-rent/details/71319501",
                    "description": "Furnished studio £1500 pcm",
                }
            }
        ]
    }
)
PAGE = f'<script type="application/ld+json">{PAYLOAD}</script>'


def _config(tmp_path: Path) -> AppConfig:
    """Point the example config at a temp folder and one Zoopla search."""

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
    return dataclasses.replace(config, paths=paths, search_urls=(search,))


def _run(config: AppConfig) -> RunResult:
    """Run the workflow without GPT or email delivery."""

    return run_pipeline(config, use_browser=False, use_gpt=False, dry_run=False, send_email=False)


def test_interrupted_outreach_is_written_on_the_next_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Listings must not be recorded as done before their message exists."""

    monkeypatch.setattr(base, "fetch_html", lambda *args, **kwargs: PAGE)
    config = _config(tmp_path)

    def crash(*args: object, **kwargs: object) -> str:
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(outreach, "generate_outreach", crash)
        with pytest.raises(OSError, match="disk full"):
            _run(config)

    result = _run(config)

    assert (result.added_count, result.outreach_count) == (1, 1)
    assert len(list(config.paths.outreach_dir.glob("*.txt"))) == 1

    repeat = _run(config)
    assert (repeat.added_count, repeat.duplicate_count, repeat.outreach_count) == (0, 1, 0)
