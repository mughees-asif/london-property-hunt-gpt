"""Card-text tests for the SpareRoom/OpenRent collector."""

from pathlib import Path

from property_hunt.collectors.text_platform import TextPlatformCollector
from property_hunt.config import load_config
from property_hunt.llm.extract import heuristic_listing
from property_hunt.models import ListingType, RawListing

CONFIG = load_config(Path(__file__).resolve().parents[1] / "config.example.toml")


def _parse(html: str) -> list[RawListing]:
    """Parse a SpareRoom-style results page."""

    return list(
        TextPlatformCollector("spareroom").parse_html(
            html,
            source_url="https://www.spareroom.co.uk/flatshare/london/hackney",
            listing_type=ListingType.ROOM,
        )
    )


def test_each_listing_gets_the_price_from_its_own_card() -> None:
    """Details beside the link belong to that listing and no other."""

    listings = _parse(
        """
        <ul>
          <li><a href="/flatshare/london/hackney/11111111"><img src="a.jpg"></a>
              <a href="/flatshare/london/hackney/11111111">Sunny room</a>
              <span>£1,200 pcm</span><br><p>Bills included</p></li>
          <li><a href="/flatshare/london/hackney/22222222">Quiet room</a>
              <span>£950 pcm</span></li>
        </ul>
        """
    )

    assert [raw.title for raw in listings] == ["Sunny room", "Quiet room"]
    assert [heuristic_listing(raw, CONFIG).price_pcm for raw in listings] == [1200, 950]
    assert "Bills included" in (listings[0].text or "")
    assert "Bills included" not in (listings[1].text or "")


def test_single_result_does_not_absorb_the_rest_of_the_page() -> None:
    """With one result, a price filter elsewhere must not become its rent."""

    (listing,) = _parse(
        """
        <body><div><div>Max price £500</div>
          <div><div><h2><a href="/flatshare/london/hackney/11111111">Sunny room</a></h2></div>
               <div>£1,200 pcm</div></div>
        </div></body>
        """
    )

    assert heuristic_listing(listing, CONFIG).price_pcm == 1200


def test_script_contents_are_not_listing_text() -> None:
    """Inline scripts inside a card are code, not advert text."""

    (listing,) = _parse(
        '<ul><li><a href="/flatshare/london/hackney/11111111">Room</a>'
        "<script>track('£9999')</script> £1,200 pcm</li></ul>"
    )

    assert listing.text == "Room £1,200 pcm"


def test_photo_and_title_links_to_one_advert_are_one_listing() -> None:
    """Two links to the same advert can carry different query strings."""

    advert = "/flatshare/flatshare_detail.pl?flatshare_id=11111111"
    listings = _parse(
        f"""
        <ul><li><a href="{advert}&photo=1">12 photos</a> <a href="{advert}">Sunny room</a>
                <span>£1,200 pcm</span></li>
            <li><a href="/flatshare/london/hackney/22222222">Quiet room</a> £950 pcm</li></ul>
        """
    )

    assert [heuristic_listing(raw, CONFIG).price_pcm for raw in listings] == [1200, 950]
