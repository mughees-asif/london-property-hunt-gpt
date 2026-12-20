"""Deterministic ranking rules applied after @llm.extract normalisation."""

from __future__ import annotations

from datetime import date, timedelta

from .ages import stated_age_ranges
from .config import AppConfig
from .household import mentions_household
from .models import BillsIncluded, Furnished, Listing, ListingType, Priority

YOUNG_OR_STUDENT_TERMS = (
    "student",
    "students",
    "under 25",
    "under-25",
    "18-25",
    "party",
    "young household",
)


def score_listing(listing: Listing, config: AppConfig) -> Listing:
    """Assign priority and notes to a canonical listing."""

    notes: list[str] = []

    if listing.listing_type == ListingType.ROOM:
        priority = _score_room(listing, config, notes)
    else:
        priority = _score_studio(listing, config, notes)

    listing.priority = priority
    if notes:
        listing.notes = _append_notes(listing.notes, notes)
    return listing


def _score_room(listing: Listing, config: AppConfig, notes: list[str]) -> Priority:
    """Score shared-room listings with bed-count and household guardrails."""

    if listing.bed_count is not None and listing.bed_count >= 4:
        notes.append("Skipped: room listing is in a 4+ bedroom property")
        return Priority.SKIP

    if listing.bed_count is None:
        notes.append("Verify bed count before messaging")

    if config.criteria.skip_student_households and any(
        mentions_household(text, YOUNG_OR_STUDENT_TERMS)
        for text in (listing.title, listing.flatmates, listing.notes)
    ):
        notes.append("Skipped or downgraded: student/young household signal")
        return Priority.SKIP

    budget = (
        config.criteria.room_budget
        if listing.bills_included == BillsIncluded.YES
        else config.criteria.room_budget_no_bills
    )
    budget_ok = listing.price_pcm is not None and listing.price_pcm <= budget
    if not budget_ok:
        notes.append("Over budget or price unknown")

    area_tier = _area_tier(listing.area, config)
    available_ok = _available_by_target(listing.available_from, config.profile.move_in_date)
    furnished_ok = listing.furnished != Furnished.NO

    ages_ok = _ages_match(listing.flatmates, config)
    if not ages_ok:
        notes.append("Flatmate ages are outside your preferred range")

    if area_tier == "primary" and budget_ok and available_ok and furnished_ok and ages_ok:
        return Priority.HIGH
    if budget_ok and area_tier in {"primary", "secondary"}:
        return Priority.MEDIUM
    return Priority.LOW


def _score_studio(listing: Listing, config: AppConfig, notes: list[str]) -> Priority:
    """Score studio and 1-bed listings against area, budget, and timing."""

    budget_ok = listing.price_pcm is not None and listing.price_pcm <= config.criteria.studio_budget
    if not budget_ok:
        notes.append("Over studio budget or price unknown")

    area_tier = _area_tier(listing.area, config)
    available_ok = _available_by_target(listing.available_from, config.profile.move_in_date)
    furnished_ok = listing.furnished != Furnished.NO

    if area_tier == "primary" and budget_ok and available_ok and furnished_ok:
        return Priority.HIGH
    if budget_ok and area_tier in {"primary", "secondary"}:
        return Priority.MEDIUM
    return Priority.LOW


def _ages_match(flatmates: str, config: AppConfig) -> bool:
    """Treat unstated ages as acceptable and require stated ones to overlap the range."""

    ranges = stated_age_ranges(flatmates)
    return not ranges or any(
        youngest <= config.criteria.flatmate_max_age and oldest >= config.criteria.flatmate_min_age
        for youngest, oldest in ranges
    )


def _area_tier(area: str, config: AppConfig) -> str:
    """Return primary, secondary, or other for configured target areas."""

    area_normalized = area.lower()
    if any(candidate.lower() in area_normalized for candidate in config.criteria.primary_areas):
        return "primary"
    if any(candidate.lower() in area_normalized for candidate in config.criteria.secondary_areas):
        return "secondary"
    return "other"


def _available_by_target(value: str, target: date) -> bool:
    """Treat missing/ambiguous dates as acceptable and explicit late dates as not."""

    if not value:
        return True
    try:
        available = date.fromisoformat(value[:10])
    except ValueError:
        return True
    return available <= target + timedelta(days=7)


def _append_notes(existing: str, notes: list[str]) -> str:
    """Append scoring notes without losing extraction notes."""

    if not existing:
        return "; ".join(notes)
    return f"{existing}; {'; '.join(notes)}"
