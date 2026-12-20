"""Fallback link-and-card collectors for platforms without embedded JSON parsing."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

from property_hunt.collectors.base import BaseCollector, absolutize_url, clean_text
from property_hunt.models import ListingType, RawListing

VOID_TAGS = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}
)


class TextPlatformCollector(BaseCollector):
    """Collector for OpenRent/SpareRoom-style pages using listing links as hints."""

    def __init__(self, platform: str) -> None:
        """Bind the generic text collector to a configured platform name."""

        self.platform = platform

    def parse_html(
        self, html: str, *, source_url: str, listing_type: ListingType
    ) -> Iterable[RawListing]:
        """Extract listing cards for later @llm.extract normalisation."""

        parser = ListingCardParser(source_url=source_url)
        parser.feed(html)
        return [
            RawListing(
                platform=self.platform,
                listing_type=listing_type,
                source_url=source_url,
                url=url,
                title=title,
                text=text,
                data={"href": url, "anchor_text": title},
            )
            for url, title, text in parser.cards()
        ]


@dataclass
class _Node:
    """One open HTML element and the listing links found inside it."""

    tag: str
    parent: _Node | None
    parts: list[str | _Node] = field(default_factory=list)
    listing_ids: set[str] = field(default_factory=set)

    def text(self) -> str:
        """Return the element's visible text, nested elements included."""

        chunks = [part if isinstance(part, str) else part.text() for part in self.parts]
        return clean_text(" ".join(chunks))


class ListingCardParser(HTMLParser):
    """Small HTML parser that pairs each listing link with the text of its card."""

    def __init__(self, *, source_url: str) -> None:
        """Initialise parser state for one source page."""

        super().__init__()
        self.source_url = source_url
        self._root = _Node(tag="", parent=None)
        self._current = self._root
        self._links: list[tuple[str, str, _Node]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Open an element and register listing links on all of its ancestors."""

        if tag in VOID_TAGS:
            return
        node = _Node(tag=tag, parent=self._current)
        self._current.parts.append(node)
        self._current = node
        url = absolutize_url(self.source_url, dict(attrs).get("href")) if tag == "a" else None
        listing_id = _listing_id(url) if url else None
        if url and listing_id:
            self._links.append((listing_id, url, node))
            ancestor: _Node | None = node
            while ancestor:
                ancestor.listing_ids.add(listing_id)
                ancestor = ancestor.parent

    def handle_data(self, data: str) -> None:
        """Keep visible text on the element that contains it."""

        if self._current.tag not in {"script", "style"}:
            self._current.parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        """Close the nearest matching element, ignoring stray end tags."""

        node: _Node | None = self._current
        while node and node.tag != tag:
            node = node.parent
        if node and node.parent:
            self._current = node.parent

    def cards(self) -> Iterable[tuple[str, str, str]]:
        """Yield URL, link text, and card text for each listing on the page."""

        seen: set[str] = set()
        for listing_id, url, link in self._links:
            title = link.text()
            if title and listing_id not in seen:
                seen.add(listing_id)
                yield url, title, self._card_for(link).text()

    def _card_for(self, link: _Node) -> _Node:
        """Return the largest element around a link that holds no other listing."""

        only_result = len(self._root.listing_ids) == 1
        card = link
        while card.parent and len(card.parent.listing_ids) == 1:
            # With a single result nothing marks the card's edge, so stop at the rent.
            if only_result and "£" in card.text():
                break
            card = card.parent
        return card


def _listing_id(url: str) -> str | None:
    """Return the advert ID in a link, or None for area, paging, and menu links."""

    normalized = url.lower()
    tokens = (
        "/flatshare/",
        "/rooms/",
        "/room/",
        "/properties-to-rent/",
        "/property-to-rent/",
        "/to-rent/",
        "/flats-to-rent/",
    )
    if not any(token in normalized for token in tokens):
        return None
    parts = urlsplit(normalized)
    path_id = re.search(r"/(\d{5,})/?$", parts.path)
    if path_id:
        return path_id.group(1)
    return parse_qs(parts.query).get("flatshare_id", [None])[0]
