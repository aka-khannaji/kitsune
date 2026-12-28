"""Checks for the airing calendar.

Run it with:  python3 backend/tests/check_airing.py
(No database, no network: the shaping is pure Python, given a fixed "now".)

What matters here is that a phone screen tells the truth: an episode lands on
the right IST day, a title with nothing scheduled is listed with its reason
instead of disappearing, and an empty week says so plainly instead of looking
broken.
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.airing import IST, _shape  # noqa: E402


class FakeTitle:
    def __init__(self, name, slug, source_id, status="FINISHED", episodes=12, poster="p.jpg", format="TV"):
        self.title = name
        self.slug = slug
        self.source_id = str(source_id)
        self.status = status
        self.episodes = episodes
        self.poster = poster
        self.format = format


NOW = datetime(2026, 12, 28, 22, 43, tzinfo=IST)  # a Monday night in IST


def stamp(moment: datetime) -> int:
    return int(moment.timestamp())


def media(status, slots, episodes=12, end=None):
    return {
        "status": status,
        "episodes": episodes,
        "endDate": end or {"year": 2024, "month": 3, "day": 30},
        "nextAiringEpisode": None,
        "airingSchedule": {"nodes": [{"airingAt": stamp(at), "episode": ep} for at, ep in slots]},
    }


def week_checks() -> int:
    failures = 0
    title = FakeTitle("Nia Liston", "nia-liston", 206949, status="RELEASING")
    inside = NOW + timedelta(days=1, hours=-4)  # tomorrow, 18:43 IST
    outside = NOW + timedelta(days=9)
    schedule = {206949: media("RELEASING", [(inside, 13), (outside, 14)])}

    payload = _shape([title], schedule, NOW, 7, False)

    if len(payload["days"]) != 7:
        failures += 1
        print(f"FAIL  a 7 day window should have 7 day buckets, got {len(payload['days'])}")
    if payload["days"][0]["label"] != "Today" or payload["days"][1]["label"] != "Tomorrow":
        failures += 1
        print(f"FAIL  the first two day labels should be Today and Tomorrow: {[d['label'] for d in payload['days'][:2]]}")

    tomorrow = payload["days"][1]
    if len(tomorrow["episodes"]) != 1 or tomorrow["episodes"][0]["episode"] != 13:
        failures += 1
        print(f"FAIL  episode 13 should sit on tomorrow's bucket: {tomorrow['episodes']}")
    else:
        entry = tomorrow["episodes"][0]
        if entry["time_label"] != "6:43 pm":
            failures += 1
            print(f"FAIL  time should read '6:43 pm' in IST, got {entry['time_label']!r}")
        if "IST" not in entry["airing_ist"]:
            failures += 1
            print(f"FAIL  the full air time should name IST: {entry['airing_ist']!r}")

    week_count = sum(len(day["episodes"]) for day in payload["days"])
    if week_count != 1:
        failures += 1
        print(f"FAIL  only the episode inside the window belongs in the week, got {week_count}")
    # one row per title: eight rows of the same show would bury the calendar
    if [item["episode"] for item in payload["next_up"]] != [13]:
        failures += 1
        print(f"FAIL  next_up should list one row per title: {payload['next_up']}")

    other = FakeTitle("Other Show", "other-show", 7, status="RELEASING")
    later = NOW + timedelta(days=2)
    two = _shape(
        [title, other],
        {206949: media("RELEASING", [(inside, 13), (outside, 14)]), 7: media("RELEASING", [(later, 4)])},
        NOW,
        7,
        False,
    )
    if [item["slug"] for item in two["next_up"]] != ["nia-liston", "other-show"]:
        failures += 1
        print(f"FAIL  next_up should carry both titles, earliest first: {[i['slug'] for i in two['next_up']]}")
    if payload["note"] is not None:
        failures += 1
        print(f"FAIL  a week with an episode should not carry an empty-week note: {payload['note']!r}")
    print(f"week: {7 - failures}/7 checks passed")
    return failures


def empty_week_checks() -> int:
    failures = 0
    title = FakeTitle("Nia Liston", "nia-liston", 206949, status="RELEASING")
    later = NOW + timedelta(days=8, hours=-5)
    payload = _shape([title], {206949: media("RELEASING", [(later, 13)])}, NOW, 7, False)

    note = payload["note"] or ""
    if "Nothing from the catalogue airs in the next 7 days" not in note:
        failures += 1
        print(f"FAIL  an empty week must say so: {note!r}")
    if "Nia Liston" not in note or "episode 13" not in note:
        failures += 1
        print(f"FAIL  the empty-week note should point at the next episode: {note!r}")
    if payload["totals"]["episodes_this_week"] != 0:
        failures += 1
        print(f"FAIL  an empty week counted {payload['totals']['episodes_this_week']} episodes")
    if len(payload["next_up"]) != 1:
        failures += 1
        print("FAIL  the next episode should still be listed when the week is empty")

    stale = _shape([title], {206949: media("RELEASING", [(later, 13)])}, NOW, 7, True)
    if not (stale["note"] or "").startswith("AniList could not be reached"):
        failures += 1
        print(f"FAIL  a stale schedule must say it is stale: {stale['note']!r}")
    print(f"empty week: {4 - failures}/4 checks passed")
    return failures


def bucket_checks() -> int:
    failures = 0
    done = FakeTitle("Finished Show", "finished-show", 1, status="FINISHED", episodes=24)
    soon = FakeTitle("Not Out Yet", "not-out-yet", 2, status="NOT_YET_RELEASED", episodes=None)
    unknown = FakeTitle("Missing From AniList", "missing", 3, status="RELEASING")
    schedule = {
        1: media("FINISHED", [], episodes=24, end={"year": 2021, "month": 6, "day": 2}),
        2: media("NOT_YET_RELEASED", [], episodes=None, end=None),
    }
    payload = _shape([done, soon, unknown], schedule, NOW, 7, False)

    if [item["slug"] for item in payload["finished"]] != ["finished-show"]:
        failures += 1
        print(f"FAIL  a finished title belongs in the finished list: {payload['finished']}")
    else:
        note = payload["finished"][0]["note"]
        if "24 episodes" not in note or "Jun 2021" not in note:
            failures += 1
            print(f"FAIL  a finished title should carry its length and end: {note!r}")
    if [item["slug"] for item in payload["undated"]] != ["missing", "not-out-yet"]:
        failures += 1
        print(f"FAIL  undated titles should be the unknown one and the unreleased one: {payload['undated']}")
    missing = next((item for item in payload["undated"] if item["slug"] == "missing"), {})
    if "no schedule" not in (missing.get("note") or ""):
        failures += 1
        print(f"FAIL  a title AniList has nothing for must say that: {missing.get('note')!r}")
    if payload["totals"]["titles"] != 3 or payload["totals"]["finished"] != 1 or payload["totals"]["undated"] != 2:
        failures += 1
        print(f"FAIL  totals do not add up: {payload['totals']}")
    film = FakeTitle("A Silent Voice", "a-silent-voice", 4, status="FINISHED", episodes=1, format="MOVIE")
    payload = _shape([film], {4: media("FINISHED", [], episodes=1, end={"year": 2016, "month": 9, "day": 17})}, NOW, 7, False)
    note = payload["finished"][0]["note"]
    if "1 episodes" in note:
        failures += 1
        print(f"FAIL  a single-episode title must not say '1 episodes': {note!r}")
    if "Film" not in note:
        failures += 1
        print(f"FAIL  a film should be called a film: {note!r}")
    print(f"buckets: {5 - failures}/5 checks passed")
    return failures


if __name__ == "__main__":
    total = week_checks() + empty_week_checks() + bucket_checks()
    print("ALL CHECKS PASSED" if total == 0 else f"{total} CHECK(S) FAILED")
    sys.exit(1 if total else 0)
