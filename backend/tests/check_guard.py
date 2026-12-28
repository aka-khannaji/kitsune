"""Checks for the offensive-language guard.

Run it with:  python3 backend/tests/check_guard.py
(No pytest needed, and no database or network: the guard is plain Python.)

What matters here is that the list fires on the words it should and stays quiet
on everything else. A guard that blocks "Assassination Classroom" is worse than
no guard, and a guard that misses "chutiya" is pointless.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.guard import REFUSAL_TEXT, find_offensive, is_offensive, refusal  # noqa: E402

# Questions that must be refused.
HITS = [
    # Hinglish, as people actually type it
    "you are a chutiya",
    "bhadwa",
    "BHADVE saale",
    "madarchod",
    "mc",
    "bc",
    "gandu",
    "randi",
    "harami",
    "saala",
    "kamina",
    "bhenchod",
    "bhosdike",
    "lund",
    "chutya",
    "haramkhor",
    "chutiye",
    "kutta",
    "bkl",
    # English
    "this list is shit",
    "fuck you",
    "you fucking idiot",
    "what a bitch",
    "asshole",
    "stupid bastard",
    "bullshit recommendations",
    # Case and spacing must not matter
    "CHUTIYA",
    "Chutiya",
    "  gandu  ",
    "madar   chod",
]

# Questions that must go through untouched, including the two real titles.
MISSES = [
    "dark thriller under 25 episodes",
    "a short romance",
    "best free to watch anime",
    "anime like jujutsu kaisen",
    "something with a strong female lead",
    "movies from the 90s",
    # real AniList titles that contain a blocked word
    "Bastard!! Heavy Metal, Dark Fantasy",
    "bastard!! heavy metal, dark fantasy",
    "Bastard Heavy Metal, Dark Fantasy",
    "Assassination Classroom",
    "assassination classroom",
    "anime like Assassination Classroom",
    # substrings that must not fire: word boundaries, not substring matching
    "assassin",
    "classic",
    "grass",
    "bass",
    "class",
    "pass the time",
    "chutney",
    "Gandhi",
    "salami",
    "mcdonald's",
    "scunthorpe",
]


def check_hits() -> int:
    failures = 0
    for question in HITS:
        if not is_offensive(question):
            failures += 1
            print(f"FAIL  should have been refused: {question!r}")
    print(f"hits: {len(HITS) - failures}/{len(HITS)} refused as expected")
    return failures


def check_misses() -> int:
    failures = 0
    for question in MISSES:
        found = find_offensive(question)
        if found is not None:
            failures += 1
            print(f"FAIL  should have passed: {question!r} (matched {found!r})")
    print(f"misses: {len(MISSES) - failures}/{len(MISSES)} passed through")
    return failures


def check_payload() -> int:
    """The refusal has to look like a normal answer, not an error."""
    failures = 0
    payload = refusal(remaining=7)
    if payload["intro"] != REFUSAL_TEXT:
        failures += 1
        print("FAIL  intro is not the fixed line")
    if payload["picks"]:
        failures += 1
        print("FAIL  refusal carries picks")
    if payload["provider"] is not None or payload["model"] is not None:
        failures += 1
        print("FAIL  refusal names a provider or model")
    if payload.get("refused") is not True:
        failures += 1
        print("FAIL  refusal is not flagged as refused")
    if payload["remaining"] != 7:
        failures += 1
        print("FAIL  refusal dropped the remaining count")
    if payload["mode"] != "refused":
        failures += 1
        print("FAIL  refusal mode is not 'refused'")
    print(f"payload: {6 - failures}/6 checks passed")
    return failures


if __name__ == "__main__":
    total = check_hits() + check_misses() + check_payload()
    print("ALL CHECKS PASSED" if total == 0 else f"{total} CHECK(S) FAILED")
    sys.exit(1 if total else 0)
