"""Checks for the browse taxonomy.

Run it with:  python3 backend/tests/check_taxonomy.py
(No database, no network: the tag shapes below are copied from AniList's own
response, including the fact that a title may carry no demographic tag at all.)

What is worth testing is the mapping, because it is the part the UI trusts: a
title tagged Shounen must land in the Shounen audience and not in the genre
list, and a title with no demographic tag must end up in no audience rather
than being guessed at.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.taxonomy import (  # noqa: E402
    DEMOGRAPHIC_TAGS,
    STORY_TAGS,
    demographics_from_tags,
    format_matches,
    story_tags_from_tags,
    tag_names,
)

# Shaped exactly like AniList's MediaTag.
SHOUNEN = [
    {"name": "Shounen", "category": "Demographic", "rank": 80},
    {"name": "Action", "category": "Theme-Action", "rank": 90},
    {"name": "Isekai", "category": "Setting-Universe", "rank": 70},
]
SEINEN = [{"name": "Seinen", "category": "Demographic", "rank": 60}]
NO_DEMOGRAPHIC = [
    {"name": "School", "category": "Setting-Scene", "rank": 75},
    {"name": "Super Power", "category": "Theme-Action", "rank": 80},
]

CASES = [
    (SHOUNEN, ["Shounen"], ["Isekai"]),
    (SEINEN, ["Seinen"], []),
    (NO_DEMOGRAPHIC, [], ["School", "Super Power"]),
    (None, [], []),
    ([], [], []),
    # a bare string list (what we store) must work as well as the dicts
    (["Josei", "Harem"], ["Josei"], ["Harem"]),
]

FORMAT_CASES = [
    ("TV", "series", True),
    ("TV_SHORT", "series", True),
    ("MOVIE", "movies", True),
    ("OVA", "ova", True),
    ("ONA", "ona", True),
    ("TV", "movies", False),
    ("MOVIE", "series", False),
    ("TV", None, True),
    (None, "series", False),
]


def check_mapping() -> int:
    failures = 0
    for tags, expected_demographics, expected_story in CASES:
        got_demographics = demographics_from_tags(tags)
        got_story = story_tags_from_tags(tags)
        if got_demographics != expected_demographics:
            failures += 1
            print(f"FAIL  demographics {got_demographics!r}, expected {expected_demographics!r}")
        if got_story != expected_story:
            failures += 1
            print(f"FAIL  story tags {got_story!r}, expected {expected_story!r}")
    print(f"mapping: {len(CASES) * 2 - failures}/{len(CASES) * 2} checks passed")
    return failures


def check_formats() -> int:
    failures = 0
    for title_format, key, expected in FORMAT_CASES:
        if format_matches(title_format, key) is not expected:
            failures += 1
            print(f"FAIL  format {title_format!r} against {key!r} should be {expected}")
    print(f"format: {len(FORMAT_CASES) - failures}/{len(FORMAT_CASES)} checks passed")
    return failures


def check_axes_are_separate() -> int:
    """A genre is never an audience, and an audience is never a genre."""
    failures = 0
    overlap = set(DEMOGRAPHIC_TAGS) & set(STORY_TAGS)
    if overlap:
        failures += 1
        print(f"FAIL  {sorted(overlap)} appear on both the audience and story axes")
    if "Shounen" in STORY_TAGS:
        failures += 1
        print("FAIL  Shounen is on the story axis; it is an audience")
    names = tag_names(SHOUNEN)
    if names != ["Shounen", "Action", "Isekai"]:
        failures += 1
        print(f"FAIL  tag_names lost or reordered tags: {names!r}")
    print(f"axes: {3 - failures}/3 checks passed")
    return failures


if __name__ == "__main__":
    total = check_mapping() + check_formats() + check_axes_are_separate()
    print("ALL CHECKS PASSED" if total == 0 else f"{total} CHECK(S) FAILED")
    sys.exit(1 if total else 0)
