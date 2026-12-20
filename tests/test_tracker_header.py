"""Header tests for @property_hunt.tracker.xlsx."""

from pathlib import Path

from openpyxl import load_workbook

from property_hunt.models import Listing, ListingType, Priority
from property_hunt.tracker.xlsx import append_new_listings, init_tracker


def test_new_tracker_has_one_header_row_then_listings(tmp_path: Path) -> None:
    """A repeated header would sort and filter as if it were a listing."""

    path = tmp_path / "tracker.xlsx"
    init_tracker(path)
    listing = Listing(
        title="Sunny room",
        platform="spareroom",
        url="https://example.com/1",
        listing_type=ListingType.ROOM,
        priority=Priority.HIGH,
    )
    append_new_listings(path, [listing])

    titles = [row[0] for row in load_workbook(path)["Listings"].iter_rows(values_only=True)]
    assert titles == ["Title", "Sunny room"]
