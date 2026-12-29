"""Checks for the three rail landings.

Run it with:  python3 backend/tests/check_rails.py
(No database, no network: the shelves are pure Python over Title rows.)

What is worth testing here is that a landing stays honest:

  * Movies never borrows a series to fill a shelf, and Shows never borrows a
    film - that scoping is the whole reason there are three landings;
  * a shelf below the minimum size is not sent, so no page opens on two cards;
  * a shelf that is a near-copy of one above it is dropped, so the same six
    films do not appear four times in four orders;
  * the ranked row is ordered by score, and its label says "Top 6" when the
    catalogue only holds six.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import rails  # noqa: E402


class FakeTitle:
    def __init__(self, name, *, format="TV", genres=(), tags=(), buckets=(), year=2020,
                 score=7.5, popularity=1000, episodes=12, duration=24, banner=True, tid=None):
        self.id = tid if tid is not None else abs(hash(name)) % 100000
        self.title = name
        self.slug = name.lower().replace(" ", "-")
        self.format = format
        self.genres = list(genres)
        self.tags = list(tags)
        self.buckets = list(buckets)
        self.year = year
        self.score = score
        self.popularity = popularity
        self.episodes = episodes
        self.duration = duration
        self.banner = "banner.jpg" if banner else None


def catalogue() -> list[FakeTitle]:
    titles = [
        FakeTitle("Film One", format="MOVIE", genres=["Action", "Drama"], year=2026, score=9.0, duration=100),
        FakeTitle("Film Two", format="MOVIE", genres=["Drama"], year=2016, score=8.8, duration=130),
        FakeTitle("Film Three", format="MOVIE", genres=["Fantasy"], year=2025, score=9.0, duration=95),
        FakeTitle("Film Four", format="MOVIE", genres=["Comedy"], year=2021, score=7.0, duration=88),
        FakeTitle("Film Five", format="MOVIE", genres=["Action"], year=2022, score=6.5, duration=118),
        FakeTitle("Film Six", format="MOVIE", genres=["Mystery"], year=2019, score=7.4, duration=104),
    ]
    # Enough series that each mood shelf can reach the minimum size: a shelf is
    # dropped below MIN_ITEMS, and the fixture has to be able to fill one.
    for index in range(4):
        titles += [
            FakeTitle(f"War Show {index}", genres=["Action"], tags=["War", "Military"],
                      score=8.5 - index * 0.1),
            FakeTitle(f"Space Show {index}", genres=["Sci-Fi"], score=8.0 - index * 0.1),
            FakeTitle(f"School Show {index}", genres=["Comedy"], tags=["School"], score=7.8 - index * 0.1),
            FakeTitle(f"Power Show {index}", genres=["Action"], tags=["Super Power"], score=8.2 - index * 0.1),
            FakeTitle(f"Romance Show {index}", genres=["Romance", "Drama"], buckets=["seasonal"],
                      score=7.6 - index * 0.1),
        ]
    titles += [
        FakeTitle("Quiet Show", genres=["Slice of Life"], score=7.2),
        FakeTitle("Classic Show", genres=["Drama"], buckets=["classics"], score=8.9),
        FakeTitle("Long Show", genres=["Drama"], episodes=64, score=8.1),
        FakeTitle("No Art Show", genres=["Drama"], banner=False, score=7.1),
    ]
    return titles


def check_landing_scope() -> int:
    failures = 0
    titles = catalogue()
    movie = rails.LANDINGS["movie"]
    tv = rails.LANDINGS["tv"]
    anime = rails.LANDINGS["anime"]

    scoped_movies = [t for t in titles if movie.covers(t)]
    if len(scoped_movies) != 6 or any(t.format != "MOVIE" for t in scoped_movies):
        print("FAIL: the Movies landing did not scope to films only")
        failures += 1

    scoped_tv = [t for t in titles if tv.covers(t)]
    if any(t.format == "MOVIE" for t in scoped_tv) or len(scoped_tv) != 24:
        print("FAIL: the Shows landing picked up a film or dropped a series")
        failures += 1

    if len([t for t in titles if anime.covers(t)]) != len(titles):
        print("FAIL: the Anime landing is not the whole catalogue")
        failures += 1
    return failures


def check_rows() -> int:
    failures = 0
    titles = catalogue()

    for key, landing in rails.LANDINGS.items():
        scoped, rows = rails.build_rows(landing, titles, rails.RAILS_BY_LANDING[key])
        ids = {t.id for t in scoped}
        for spec, members in rows:
            if len(members) < rails.MIN_ITEMS:
                print(f"FAIL: {key} sent the shelf {spec.key!r} with {len(members)} titles")
                failures += 1
            if not {t.id for t in members} <= ids:
                print(f"FAIL: {key} sent a title from another landing on {spec.key!r}")
                failures += 1

    # Films: every shelf here is a subset of the same six, so the near-copy rule
    # must leave at most a couple of shelves rather than six.
    _, movie_rows = rails.build_rows(rails.LANDINGS["movie"], titles, rails.MOVIE_RAILS)
    if len(movie_rows) > 3:
        print(f"FAIL: the Movies landing repeated itself in {len(movie_rows)} shelves")
        failures += 1

    # Shows: the mood shelves must be there, and "new this season" must lead.
    _, tv_rows = rails.build_rows(rails.LANDINGS["tv"], titles, rails.TV_RAILS)
    keys = [spec.key for spec, _ in tv_rows]
    if not keys or keys[0] != "seasonal":
        print(f"FAIL: Shows did not open on the season shelf (got {keys[:1]})")
        failures += 1
    for wanted in ("war", "space", "school", "power"):
        if wanted not in keys:
            print(f"FAIL: the Shows landing is missing the {wanted!r} shelf")
            failures += 1

    # A shelf already shown in the Top 10 is not repeated underneath it.
    top = rails.top_ten([t for t in titles if rails.LANDINGS["movie"].covers(t)])
    _, movie_rows_after_top = rails.build_rows(
        rails.LANDINGS["movie"], titles, rails.MOVIE_RAILS, already={t.id for t in top}
    )
    for spec, members in movie_rows_after_top:
        if {t.id for t in members} == {t.id for t in top}:
            print(f"FAIL: the shelf {spec.key!r} repeats the Top 10 exactly")
            failures += 1
    return failures


def check_top_and_hero() -> int:
    failures = 0
    titles = [t for t in catalogue() if rails.LANDINGS["movie"].covers(t)]

    top = rails.top_ten(titles)
    if len(top) != 6:
        print(f"FAIL: the ranked row returned {len(top)} films out of six")
        failures += 1
    scores = [float(t.score or 0) for t in top]
    if scores != sorted(scores, reverse=True):
        print(f"FAIL: the ranked row is not ordered by score: {scores}")
        failures += 1
    if rails.top_label(6) != "Top 6 this week":
        print(f"FAIL: six titles were labelled {rails.top_label(6)!r}")
        failures += 1
    if rails.top_label(10) != "Top 10 this week":
        print(f"FAIL: ten titles were labelled {rails.top_label(10)!r}")
        failures += 1

    hero = rails.hero_pool(catalogue(), size=5)
    if any(not t.banner for t in hero):
        print("FAIL: the hero picked a title with no banner while banners existed")
        failures += 1
    return failures


def main() -> int:
    failures = check_landing_scope() + check_rows() + check_top_and_hero()
    if failures:
        print(f"{failures} check(s) failed")
        return 1
    print("rails: all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
