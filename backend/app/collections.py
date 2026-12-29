"""Collections: the franchises in the catalogue, in watch order.

The catalogue has no "collection" field. What it does have is the naming anime
actually uses: a franchise keeps one name and adds a marker to it - a season
number, "Final Season", "Part 2", a colon and a subtitle, "The Movie". So a
collection is derived from the titles themselves:

  Attack on Titan, Attack on Titan Season 2, ... Final Season   -> one collection
  Naruto, Naruto: Shippuden                                     -> one collection
  Chainsaw Man, Chainsaw Man - The Movie: Reze Arc              -> one collection

Two rules keep this honest:

  * a collection needs at least two titles. One title is not a franchise, and a
    landing full of one-title "collections" would be padding;
  * the order is release order (year, then season, then part). It is not claimed
    to be the ideal viewing order - for Fate or Monogatari that is a different
    argument - so the page says "in release order" and nothing stronger.

Anything the rule cannot see stays out of a collection. It is a derivation, not
a source of truth, and the page says so.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .models import Title

# Markers that continue a franchise rather than starting a new one. Applied
# repeatedly, so "Season 2 Part 2" loses both.
_TAIL_MARKERS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\s*[-–:]\s*the movie\b.*$",
        r"\s+the movie\b.*$",
        r"\s*[-–:]\s*fan letter\b.*$",
        r"\s+fan letter\b.*$",
        r"\s+final season\b$",
        r"\s+season\s+\d+\b.*$",
        r"\s+season\s+[ivx]+\b.*$",
        r"\s+\d+(st|nd|rd|th)\s+season\b.*$",
        r"\s+part\s+\d+\b.*$",
        r"\s*\(\d{4}\)\s*$",
    )
)

# A subtitle after a colon or dash usually belongs to the same franchise
# ("Naruto: Shippuden"), so the part before it is the collection name.
_SUBTITLE = re.compile(r"\s*[:–]\s+")

# A season number for ordering, read from the part that was stripped.
_SEASON = re.compile(r"season\s+(\d+)", re.IGNORECASE)
_PART = re.compile(r"part\s+(\d+)", re.IGNORECASE)

MIN_TITLES = 2


@dataclass
class Collection:
    key: str
    title: str
    titles: list[Title] = field(default_factory=list)

    @property
    def years(self) -> list[int]:
        return sorted({t.year for t in self.titles if t.year})

    @property
    def year_label(self) -> str:
        years = self.years
        if not years:
            return "Year unknown"
        if len(years) == 1:
            return str(years[0])
        return f"{years[0]}-{years[-1]}"


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "collection"


def base_name(title: str) -> str:
    """The franchise name a title belongs to, as it appears in the title."""
    name = title.strip()
    # Cut a subtitle only when there is a real name in front of it.
    head = _SUBTITLE.split(name, maxsplit=1)[0].strip()
    if len(head) >= 3:
        name = head
    for _ in range(4):
        before = name
        for marker in _TAIL_MARKERS:
            name = marker.sub("", name).strip()
        if name == before:
            break
    return name.strip(" -–:.,!") or title.strip()


def _order_key(title: Title):
    season = _SEASON.search(title.title or "")
    part = _PART.search(title.title or "")
    return (
        title.year is None,  # an unknown year sorts last
        title.year or 0,
        int(season.group(1)) if season else 0,
        int(part.group(1)) if part else 0,
        title.title or "",
    )


def build(titles: list[Title]) -> list[Collection]:
    """Every franchise in the catalogue with two or more titles, newest first."""
    grouped: dict[str, Collection] = {}
    for title in titles:
        base = base_name(title.title or "")
        key = slugify(base)
        collection = grouped.get(key)
        if collection is None:
            collection = Collection(key=key, title=base)
            grouped[key] = collection
        collection.titles.append(title)

    collections = [c for c in grouped.values() if len(c.titles) >= MIN_TITLES]
    for collection in collections:
        collection.titles.sort(key=_order_key)
    # The biggest franchises first, then the most recent, then alphabetical.
    collections.sort(
        key=lambda c: (-len(c.titles), -(max(c.years) if c.years else 0), c.title.lower())
    )
    return collections


def find(titles: list[Title], key: str) -> Collection | None:
    for collection in build(titles):
        if collection.key == key:
            return collection
    return None
