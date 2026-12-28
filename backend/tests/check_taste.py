"""Checks for the rating-based taste profile.

Run it with:  python3 backend/tests/check_taste.py
(No database, no network, no model: the profile is pure Python.)

The thing worth testing is honesty. A reason line must name an overlap that
really exists between the pick and a title the viewer rated well, and it must
not appear at all when there is nothing to point at.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.taste import build_profile, overlap_score, rank, top_axes, why_for  # noqa: E402


class FakeTitle:
    def __init__(self, name, genres, tags, slug="x"):
        self.title = name
        self.genres = genres
        self.tags = tags
        self.slug = slug


JJK = FakeTitle("Jujutsu Kaisen", ["Action", "Supernatural"], ["Super Power", "School"], slug="jujutsu-kaisen")
AOT = FakeTitle("Attack on Titan", ["Action", "Drama"], ["Military", "Survival"], slug="attack-on-titan")
QUIET = FakeTitle("A Quiet Drama", ["Drama", "Slice of Life"], ["Iyashikei"], slug="a-quiet-drama")
CHEAP = FakeTitle("A Cheap Comedy", ["Comedy"], ["Parody"], slug="a-cheap-comedy")

# What the picks look like on the wire.
SHARED_TAGS = {"genres": ["Action", "Supernatural"], "tags": ["Super Power", "School"]}
SHARED_GENRE = {"genres": ["Action"], "tags": []}
NO_OVERLAP = {"genres": ["Romance"], "tags": ["Time Travel"]}


def profile_checks() -> int:
    failures = 0
    profile = build_profile([(JJK, 9), (AOT, 8), (CHEAP, 3)])
    if not profile.has_signal:
        failures += 1
        print("FAIL  a profile with three ratings reported no signal")
    genres, tags = top_axes(profile)
    if "Action" not in genres:
        failures += 1
        print(f"FAIL  Action should lead the genre lean, got {genres}")
    if "Comedy" in genres:
        failures += 1
        print("FAIL  a title rated 3 leaked into the liked genres")
    if "Comedy" not in profile.avoided:
        failures += 1
        print("FAIL  a title rated 3 was not recorded as something to avoid")
    empty = build_profile([])
    if empty.has_signal or why_for(SHARED_TAGS["genres"], SHARED_TAGS["tags"], empty) is not None:
        failures += 1
        print("FAIL  an empty profile produced a signal or a reason")
    print(f"profile: {4 - failures}/4 checks passed")
    return failures


def reason_checks() -> int:
    failures = 0
    profile = build_profile([(JJK, 9), (AOT, 8)])

    tag_reason = why_for(SHARED_TAGS["genres"], SHARED_TAGS["tags"], profile)
    if not tag_reason or "Jujutsu Kaisen" not in tag_reason or "9" not in tag_reason:
        failures += 1
        print(f"FAIL  tag overlap reason missing the rated title or score: {tag_reason!r}")
    if tag_reason and "tags" not in tag_reason:
        failures += 1
        print(f"FAIL  tag overlap should say 'tags': {tag_reason!r}")

    genre_reason = why_for(SHARED_GENRE["genres"], SHARED_GENRE["tags"], profile)
    if not genre_reason or "genre" not in genre_reason:
        failures += 1
        print(f"FAIL  genre-only overlap should say 'genre': {genre_reason!r}")

    if why_for(NO_OVERLAP["genres"], NO_OVERLAP["tags"], profile) is not None:
        failures += 1
        print("FAIL  a pick with no overlap was given a reason anyway")

    # a title rated below the floor must never be cited as a reason
    low = build_profile([(QUIET, 3)])
    if why_for(["Drama"], ["Iyashikei"], low) is not None:
        failures += 1
        print("FAIL  a disliked title was cited as a reason")

    # a pick that is itself a rated title says so, and never cites itself as
    # the "other" title it overlaps with
    self_reason = why_for(["Action", "Supernatural"], ["Super Power", "School"], profile, slug=JJK.slug)
    if self_reason != "you rated this 9":
        failures += 1
        print(f"FAIL  a rated pick should say the viewer rated it: {self_reason!r}")
    print(f"reasons: {6 - failures}/6 checks passed")
    return failures


def ranking_checks() -> int:
    failures = 0
    profile = build_profile([(JJK, 9)])
    ordered = rank([AOT, QUIET, JJK], profile)
    if ordered[0] is not JJK:
        failures += 1
        print(f"FAIL  the title sharing the most with the profile did not rank first: {[t.title for t in ordered]}")
    if overlap_score(["Action"], ["Super Power"], profile) <= overlap_score(["Romance"], [], profile):
        failures += 1
        print("FAIL  overlap score does not prefer the matching title")
    if [t.title for t in rank([AOT, QUIET], build_profile([]))] != ["Attack on Titan", "A Quiet Drama"]:
        failures += 1
        print("FAIL  rank changed the order with no profile to rank by")
    print(f"ranking: {3 - failures}/3 checks passed")
    return failures


if __name__ == "__main__":
    total = profile_checks() + reason_checks() + ranking_checks()
    print("ALL CHECKS PASSED" if total == 0 else f"{total} CHECK(S) FAILED")
    sys.exit(1 if total else 0)
