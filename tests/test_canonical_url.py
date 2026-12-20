"""URL-identity tests for tracker dedupe."""

from pathlib import Path

from property_hunt.models import Listing, ListingType, Priority, canonicalize_url
from property_hunt.tracker.xlsx import append_new_listings

ADVERT = "https://www.spareroom.co.uk/flatshare/flatshare_detail.pl?flatshare_id="


def _listing(url: str) -> Listing:
    """Build a trackable listing for a URL."""

    return Listing(
        title="Room",
        platform="spareroom",
        url=url,
        listing_type=ListingType.ROOM,
        priority=Priority.HIGH,
    )


def test_same_spareroom_advert_from_a_later_search_is_a_duplicate(tmp_path: Path) -> None:
    """SpareRoom adds a fresh search_id to every results page."""

    tracker = tmp_path / "tracker.xlsx"
    append_new_listings(tracker, [_listing(f"{ADVERT}17712141&search_id=111&city_id=9")])

    result = append_new_listings(
        tracker, [_listing(f"{ADVERT}17712141&search_id=222&search_results=%2Fflatshare%2F")]
    )

    assert (len(result.added), len(result.duplicates)) == (0, 1)


def test_search_context_is_removed_from_path_style_adverts() -> None:
    """Adverts with the ID in the path carry the same search parameters."""

    url = "https://www.spareroom.co.uk/flatshare/london/hackney/18516768?search_id=111"

    assert canonicalize_url(url) == (
        "https://www.spareroom.co.uk/flatshare/london/hackney/18516768"
    )


def test_different_spareroom_adverts_stay_different() -> None:
    """The advert ID itself must survive."""

    assert canonicalize_url(f"{ADVERT}1&search_id=5") != canonicalize_url(f"{ADVERT}2&search_id=5")


def test_other_sites_keep_their_query_parameters() -> None:
    """search_id is only known to be noise on SpareRoom."""

    url = "https://example.com/view?search_id=5"

    assert canonicalize_url(url) == url


def test_unfamiliar_spareroom_parameters_are_kept() -> None:
    """An ID format we do not know must not merge two adverts into one."""

    base = "https://www.spareroom.co.uk/flats-to-rent/detail.pl?advert="

    assert canonicalize_url(f"{base}1") != canonicalize_url(f"{base}2")
