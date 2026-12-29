"""Checks for the derived collections.

Run it with:  python3 backend/tests/check_collections.py
(No database, no network: the grouping is pure Python over Title rows.)

The grouping is a heuristic, so it is worth pinning down what it is allowed to
claim: a franchise keeps its name and adds a marker (season, part, subtitle, the
movie), and a one-title "collection" is not a collection at all.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import collections  # noqa: E402


class FakeTitle:
    def __init__(self, name, year=None, tid=None):
        self.id = tid if tid is not None else abs(hash(name)) % 100000
        self.title = name
        self.year = year
        self.slug = name.lower().replace(" ", "-")
        self.poster = "poster.jpg"
        self.banner = "banner.jpg"


def check_base_name() -> int:
    failures = 0
    cases = {
        "Attack on Titan Season 2": "Attack on Titan",
        "Attack on Titan Final Season": "Attack on Titan",
        "Attack on Titan Season 3 Part 2": "Attack on Titan",
        "Gintama Season 2 Part 2": "Gintama",
        "Gintama: THE VERY FINAL": "Gintama",
        "Naruto: Shippuden": "Naruto",
        "BLEACH: Thousand-Year Blood War - The Calamity": "BLEACH",
        "Chainsaw Man – The Movie: Reze Arc": "Chainsaw Man",
        "My Hero Academia 2nd Season": "My Hero Academia",
        "Hunter x Hunter (2011)": "Hunter x Hunter",
        "Steins;Gate": "Steins;Gate",
        "Re:ZERO -Starting Life in Another World- Season 4": "Re:ZERO -Starting Life in Another World",
    }
    for title, expected in cases.items():
        got = collections.base_name(title)
        if got != expected:
            print(f"FAIL: {title!r} grouped as {got!r}, expected {expected!r}")
            failures += 1
    return failures


def check_build() -> int:
    failures = 0
    titles = [
        FakeTitle("Attack on Titan", 2013),
        FakeTitle("Attack on Titan Season 2", 2017),
        FakeTitle("Attack on Titan Season 3 Part 2", 2019),
        FakeTitle("Attack on Titan Final Season", 2020),
        FakeTitle("Chainsaw Man", 2022),
        FakeTitle("Chainsaw Man – The Movie: Reze Arc", 2025),
        # A franchise the catalogue holds only once is not a collection.
        FakeTitle("Vinland Saga", 2019),
        FakeTitle("Monster", 2004),
    ]
    built = collections.build(titles)
    by_key = {collection.key: collection for collection in built}

    if set(by_key) != {"attack-on-titan", "chainsaw-man"}:
        print(f"FAIL: built {sorted(by_key)} - expected two franchises and no singletons")
        failures += 1

    aot = by_key.get("attack-on-titan")
    if aot:
        order = [title.title for title in aot.titles]
        expected = [
            "Attack on Titan",
            "Attack on Titan Season 2",
            "Attack on Titan Season 3 Part 2",
            "Attack on Titan Final Season",
        ]
        if order != expected:
            print(f"FAIL: release order is {order}")
            failures += 1
        if aot.year_label != "2013-2020":
            print(f"FAIL: year label is {aot.year_label!r}")
            failures += 1

    # The biggest franchise leads the landing.
    if built and built[0].key != "attack-on-titan":
        print(f"FAIL: the landing leads with {built[0].key!r}")
        failures += 1

    # A title with no year sorts last rather than first.
    undated = collections.build(
        [
            FakeTitle("Black Clover Season 2", 2026),
            FakeTitle("Black Clover Final Season", None),
            FakeTitle("Black Clover", 2017),
        ]
    )
    if undated:
        order = [title.title for title in undated[0].titles]
        if order[-1] != "Black Clover Final Season":
            print(f"FAIL: an undated title did not sort last: {order}")
            failures += 1
    return failures


def check_find() -> int:
    failures = 0
    titles = [FakeTitle("Naruto", 2002), FakeTitle("Naruto: Shippuden", 2007)]
    found = collections.find(titles, "naruto")
    if found is None or len(found.titles) != 2:
        print("FAIL: find() did not return the Naruto collection")
        failures += 1
    if collections.find(titles, "not-a-collection") is not None:
        print("FAIL: find() invented a collection that does not exist")
        failures += 1
    return failures


def main() -> int:
    failures = check_base_name() + check_build() + check_find()
    if failures:
        print(f"{failures} check(s) failed")
        return 1
    print("collections: all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
