"""The three rail landings: Movies, Shows and Anime.

Each landing is a hero, a row of provider tiles, a Top 10 and a stack of themed
rails. The rails are declared here as data (a label, a one-line reason and a
test over a Title) rather than written out per page, so the API decides what a
shelf is and the page only lays out whatever arrives.

Two rules this file follows:

  * a rail is only sent when the catalogue can fill it. MIN_ITEMS is the floor,
    so a landing never shows a shelf with two lonely cards on it;
  * every rail is scoped to its own landing. The Movies page never borrows a
    series to fill a row, which is the whole point of having three landings.

The catalogue is a few dozen titles, so each test runs in Python over one read
of the table. A catalogue in the thousands would push the same tests into SQL.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .models import Title
from .taxonomy import format_matches

# A shelf below this many titles is not worth a heading.
MIN_ITEMS = 4

RAIL_LIMIT = 20

# How many provider tiles a landing shows. Six fits one phone screen without a
# scroll and still names the services most of the catalogue is on.
PROVIDER_TILES = 6


@dataclass(frozen=True)
class Landing:
    key: str
    label: str
    tagline: str
    formats: tuple[str, ...] | None  # None means the whole catalogue

    def covers(self, title: Title) -> bool:
        if self.formats is None:
            return True
        return any(format_matches(title.format, key) for key in self.formats)


@dataclass(frozen=True)
class RailSpec:
    key: str
    label: str
    tagline: str
    test: Callable[[Title], bool]
    sort: str = "popularity"  # popularity | score | newest
    limit: int = RAIL_LIMIT


LANDINGS: dict[str, Landing] = {
    "movie": Landing(
        key="movie",
        label="Movies",
        tagline="Feature films, start to finish. One sitting each.",
        formats=("movies",),
    ),
    "tv": Landing(
        key="tv",
        label="Shows",
        tagline="Series to sink into, a season at a time.",
        formats=("series", "ona"),
    ),
    "anime": Landing(
        key="anime",
        label="Anime",
        tagline="The whole catalogue, films and series together.",
        formats=None,
    ),
}


# --- the tests a rail is built from ---------------------------------------

def _genres(*names: str) -> Callable[[Title], bool]:
    wanted = set(names)
    return lambda title: bool(wanted & set(title.genres or []))


def _all_genres(*names: str) -> Callable[[Title], bool]:
    wanted = set(names)
    return lambda title: wanted.issubset(set(title.genres or []))


def _tags(*names: str) -> Callable[[Title], bool]:
    wanted = set(names)
    return lambda title: bool(wanted & set(title.tags or []))


def _bucket(name: str) -> Callable[[Title], bool]:
    return lambda title: name in (title.buckets or [])


def _any(*tests: Callable[[Title], bool]) -> Callable[[Title], bool]:
    return lambda title: any(test(title) for test in tests)


def _short(limit: int) -> Callable[[Title], bool]:
    return lambda title: (title.episodes or 0) <= limit and (title.episodes or 0) > 0


def _long(limit: int) -> Callable[[Title], bool]:
    return lambda title: (title.episodes or 0) >= limit


def _under(minutes: int) -> Callable[[Title], bool]:
    return lambda title: bool(title.duration) and title.duration <= minutes


ALWAYS: Callable[[Title], bool] = lambda title: True


# --- the shelves ----------------------------------------------------------

# Mood rails, not genre rails: each heading is the reason to watch, and the
# test behind it is the genres and tags that actually make that mood.
CHAOS = _any(_all_genres("Action", "Psychological"), _genres("Thriller", "Horror"), _tags("Gore", "Revenge"))
SPACE = _any(_genres("Sci-Fi", "Mecha"))
WAR = _any(_tags("War", "Military", "Politics"), _all_genres("Action", "Historical"))
SCHOOL = _any(_tags("School", "Coming of Age"))
POWER = _tags("Super Power")
MYSTERY = _any(_genres("Mystery"), _tags("Conspiracy"))
FANTASY = _genres("Fantasy")
ROMANCE = _genres("Romance")
DARK = _any(_genres("Horror", "Supernatural"))
COMEDY = _genres("Comedy")
SPORTS = _genres("Sports")

MOVIE_RAILS: tuple[RailSpec, ...] = (
    RailSpec("newest", "In theaters rn", "The newest films in the catalogue", ALWAYS, sort="newest"),
    RailSpec("score", "Films worth the ticket", "The highest rated films here", ALWAYS, sort="score"),
    RailSpec("chaos", "In the mood for chaos", "Action, and a lot of it", _genres("Action")),
    RailSpec("feels", "Films that wreck you", "Drama that lands hard", _genres("Drama")),
    RailSpec("fantasy", "Other worlds", "Fantasy and adventure", _any(FANTASY, _genres("Adventure"))),
    RailSpec("classics", "Certified classics", "Films that still hold up", _bucket("classics")),
    RailSpec("short", "Under two hours", "Fits an evening", _under(120)),
)

TV_RAILS: tuple[RailSpec, ...] = (
    RailSpec("seasonal", "New this season", "Fall 2026 simulcasts", _bucket("seasonal")),
    RailSpec("war", "Lock in, it's war", "Strategy, stakes, no filler", WAR),
    RailSpec("chaos", "In the mood for chaos", "Action with the pressure left on", CHAOS),
    RailSpec("space", "Brain off, space on", "Sci-fi and mecha", SPACE),
    RailSpec("school", "School's out", "Classrooms, clubs and festivals", SCHOOL),
    RailSpec("power", "Super powered", "People who can do the impossible", POWER),
    RailSpec("mystery", "Slow-burn mysteries", "Puzzles that take their time", MYSTERY),
    RailSpec("fantasy", "Fantasy worlds", "Magic, maps and monsters", FANTASY),
    RailSpec("romance", "Romance that hurts", "Love, and what it costs", ROMANCE),
    RailSpec("horror", "After midnight", "Horror and the supernatural", DARK),
    RailSpec("binge", "Binge in a weekend", "Thirteen episodes or fewer", _short(13)),
    RailSpec("long", "The long haul", "Twenty-four episodes and up", _long(24)),
    RailSpec("comedy", "Comedy to reset", "Something lighter", COMEDY),
    RailSpec("sports", "Sports, but anime", "Training arcs and final sets", SPORTS),
    RailSpec("classics", "Certified classics", "Series that still hold up", _bucket("classics")),
    RailSpec("popular", "Everyone is watching", "The most popular here right now", ALWAYS),
)

ANIME_RAILS: tuple[RailSpec, ...] = (
    RailSpec("seasonal", "New this season", "Fall 2026 simulcasts", _bucket("seasonal")),
    RailSpec("war", "Lock in, it's war", "Strategy, stakes, no filler", WAR),
    RailSpec("chaos", "In the mood for chaos", "Action with the pressure left on", CHAOS),
    RailSpec("space", "Brain off, space on", "Sci-fi and mecha", SPACE),
    RailSpec("films", "Films on Kitsune", "One sitting each", lambda t: format_matches(t.format, "movies")),
    RailSpec("school", "School's out", "Classrooms, clubs and festivals", SCHOOL),
    RailSpec("power", "Super powered", "People who can do the impossible", POWER),
    RailSpec("mystery", "Slow-burn mysteries", "Puzzles that take their time", MYSTERY),
    RailSpec("fantasy", "Fantasy worlds", "Magic, maps and monsters", FANTASY),
    RailSpec("romance", "Romance that hurts", "Love, and what it costs", ROMANCE),
    RailSpec("horror", "After midnight", "Horror and the supernatural", DARK),
    RailSpec("binge", "Binge in a weekend", "Thirteen episodes or fewer", _short(13)),
    RailSpec("comedy", "Comedy to reset", "Something lighter", COMEDY),
    RailSpec("sports", "Sports, but anime", "Training arcs and final sets", SPORTS),
    RailSpec("classics", "Certified classics", "Everything that still holds up", _bucket("classics")),
    RailSpec("popular", "Everyone is watching", "The most popular here right now", ALWAYS),
)

RAILS_BY_LANDING: dict[str, tuple[RailSpec, ...]] = {
    "movie": MOVIE_RAILS,
    "tv": TV_RAILS,
    "anime": ANIME_RAILS,
}


def order(titles: list[Title], sort: str) -> list[Title]:
    """Popularity unless the rail asks for something else. A missing value sorts
    last rather than as a zero, so an unrated title never leads a shelf."""
    if sort == "score":
        return sorted(titles, key=lambda t: (float(t.score or 0), t.popularity or 0), reverse=True)
    if sort == "newest":
        return sorted(titles, key=lambda t: (t.year or 0, t.popularity or 0), reverse=True)
    return sorted(titles, key=lambda t: t.popularity or 0, reverse=True)


def build_rows(
    landing: Landing,
    titles: list[Title],
    specs: tuple[RailSpec, ...],
    already: set[int] | None = None,
):
    """The rows for one landing, in declaration order, minus the empty ones.

    `already` holds the titles the page has shown above the shelves - the Top 10
    row - so a shelf that repeats it is dropped too.

    Returns (spec, members) pairs so the router can turn members into cards with
    the stats it already loaded; nothing here touches the database.
    """
    scoped = [title for title in titles if landing.covers(title)]
    rows = []
    kept: list[set[int]] = [set(already or ())]
    for spec in specs:
        members = order([title for title in scoped if spec.test(title)], spec.sort)[: spec.limit]
        if len(members) < MIN_ITEMS:
            continue
        ids = {title.id for title in members}
        # Shelves on a small catalogue overlap, and that is fine - but a shelf
        # that is the same titles as one above it, in a different order, reads
        # as a bug. Keep it only if it is not a near-copy of an earlier shelf.
        if any(len(ids & other) / max(len(ids | other), 1) >= 0.8 for other in kept):
            continue
        rows.append((spec, members))
        kept.append(ids)
    return scoped, rows


def hero_pool(scoped: list[Title], size: int = 5) -> list[Title]:
    """The landing's hero: the most popular titles that have artwork wide enough
    to fill a screen. A title with no banner would leave half the hero empty."""
    with_art = [title for title in scoped if title.banner]
    pool = order(with_art or scoped, "popularity")
    return pool[:size]


def top_ten(scoped: list[Title], size: int = 10) -> list[Title]:
    """The ranked row. Score first, popularity as the tie-break, because a
    ranking of the most popular titles is just the popularity row again."""
    return sorted(scoped, key=lambda t: (float(t.score or 0), t.popularity or 0), reverse=True)[:size]


def top_label(count: int) -> str:
    """Ten when there are ten, otherwise the honest number."""
    return "Top 10 this week" if count >= 10 else f"Top {count} this week"
