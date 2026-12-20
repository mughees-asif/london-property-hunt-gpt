"""Link-filter tests: only property pages should become listings."""

import json

from property_hunt.collectors.rightmove import RightmoveCollector
from property_hunt.collectors.text_platform import TextPlatformCollector
from property_hunt.models import ListingType


def _text_urls(platform: str, source_url: str, hrefs: list[str]) -> list[str | None]:
    """Parse a page of plain links and return the URLs kept as listings."""

    html = "".join(f'<a href="{href}">link text</a>' for href in hrefs)
    collector = TextPlatformCollector(platform)
    return [
        raw.url
        for raw in collector.parse_html(html, source_url=source_url, listing_type=ListingType.ROOM)
    ]


def test_rightmove_ignores_photos_agents_and_navigation() -> None:
    """Nested media, agent, and menu URLs are not properties."""

    payload = {
        "nav": [{"url": "/house-prices.html", "title": "House prices"}],
        "properties": [
            {
                "propertyUrl": "/properties/88019196#/?channel=RES_LET",
                "displayAddress": "Hackney Road, London, E2",
                "images": [{"url": "https://media.rightmove.co.uk/a.jpg"}],
                "customer": {"url": "/estate-agents/agent/example.html"},
            }
        ],
    }
    html = f'<script id="__NEXT_DATA__">{json.dumps(payload)}</script>'

    listings = RightmoveCollector().parse_html(
        html,
        source_url="https://www.rightmove.co.uk/property-to-rent/find.html",
        listing_type=ListingType.STUDIO,
    )

    assert [raw.url for raw in listings] == [
        "https://www.rightmove.co.uk/properties/88019196#/?channel=RES_LET"
    ]


def test_spareroom_keeps_adverts_and_drops_navigation() -> None:
    """Area, paging, and search links share the advert path prefix."""

    urls = _text_urls(
        "spareroom",
        "https://www.spareroom.co.uk/flatshare/london/hackney",
        [
            "/flatshare/london",
            "/flatshare/?offset=10&search_id=123456789",
            "/flatshare/london/hackney/page2",
            "/flatshare/london/hackney/18516768",
            "/flatshare/flatshare_detail.pl?flatshare_id=17712141&search_id=1",
        ],
    )

    assert urls == [
        "https://www.spareroom.co.uk/flatshare/london/hackney/18516768",
        "https://www.spareroom.co.uk/flatshare/flatshare_detail.pl?flatshare_id=17712141&search_id=1",
    ]


def test_openrent_keeps_adverts_and_drops_search_pages() -> None:
    """OpenRent search pages also live under a to-rent path."""

    urls = _text_urls(
        "openrent",
        "https://www.openrent.co.uk/properties-to-rent/london",
        [
            "/properties-to-rent/london?term=Hackney",
            "/property-to-rent/london/room-in-a-shared-flat-hackney-e9/2905611",
        ],
    )

    assert urls == [
        "https://www.openrent.co.uk/property-to-rent/london/room-in-a-shared-flat-hackney-e9/2905611"
    ]
