"""Checks for the parts of Ask Kitsune that hold no database and no network.

Run it with:  python3 backend/tests/check_assistant.py
(No pytest needed, so it runs on a bare Python install.)

What is worth testing here is the question parser, because every recommendation
depends on it: if "under 25 episodes" is read as 25 instead of 24, the answer is
wrong in a way nobody notices.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.assistant import Filters, _hash, parse_question, read_json_reply, reply_text  # noqa: E402

CASES = [
    ("something dark and psychological under 25 episodes", {"genres": ["Psychological", "Thriller"], "max_episodes": 24}),
    ("a short romance", {"genres": ["Romance"], "max_episodes": 13}),
    ("max 12 episodes of comedy", {"genres": ["Comedy"], "max_episodes": 12}),
    ("more than 100 episodes of action", {"genres": ["Action"], "min_episodes": 101}),
    ("an anime movie from the 90s", {"format": "MOVIE", "year_from": 1990, "year_to": 1999}),
    ("best free to watch anime", {"free_only": True, "best_first": True}),
    ("a 2020s sci-fi series", {"genres": ["Sci-Fi"], "format": "TV", "year_from": 2020, "year_to": 2029}),
]


def check_parser() -> int:
    failures = 0
    for question, expected in CASES:
        filters = parse_question(question)
        for field, value in expected.items():
            actual = getattr(filters, field)
            if actual != value:
                failures += 1
                print(f"FAIL  {question!r}: {field} was {actual!r}, expected {value!r}")
    print(f"parser: {len(CASES)} questions checked, {failures} failures")
    return failures


def check_cache_key() -> int:
    """Whitespace and capitalisation must not create a second cache entry."""
    failures = 0
    a = _hash("Dark   Thriller")
    b = _hash("dark thriller")
    if a != b:
        failures += 1
        print("FAIL  cache key differs for the same question in different case/spacing")
    if _hash("dark thriller") == _hash("dark thriller under 12"):
        failures += 1
        print("FAIL  two different questions share a cache key")
    print(f"cache key: {2 - failures}/2 checks passed")
    return failures


def check_relaxing() -> int:
    """Filters is copied when a constraint is dropped; the original must survive."""
    failures = 0
    original = parse_question("dark thriller movie from the 90s under 12 episodes")
    copy = Filters(**{**original.__dict__})
    copy.year_from = copy.year_to = None
    if original.year_from != 1990:
        failures += 1
        print("FAIL  relaxing a copy changed the original filters")
    print(f"relaxing: {'ok' if failures == 0 else 'failed'}")
    return failures


def check_reply_shapes() -> int:
    """A provider that answers with nothing must fail readably, not crash.

    This is the bug that made a rate-limited Groq turn into a worse answer than
    no fallback at all: OpenRouter's free router answers with content: null when
    it picks a reasoning-only model, None.strip() raised AttributeError, and the
    page could only say "OpenRouter did not answer (AttributeError)".
    """
    failures = 0
    for body, expected in (
        ({}, ""),
        ({"choices": []}, ""),
        ({"choices": [None]}, ""),
        ({"choices": [{"message": None}]}, ""),
        ({"choices": [{"message": {"content": None}}]}, ""),
        ({"choices": [{"message": {"content": [{"type": "text", "text": "hi"}]}}]}, "hi"),
        ({"choices": [{"message": {"content": '{"picks": []}'}}]}, '{"picks": []}'),
    ):
        actual = reply_text(body)
        if actual != expected:
            failures += 1
            print(f"FAIL  reply_text({body!r}) was {actual!r}, expected {expected!r}")

    for nothing in (None, "", "   ", {"not": "text"}):
        try:
            read_json_reply(nothing)
        except ValueError:
            continue
        except Exception as exc:  # noqa: BLE001 - any other type is the bug
            failures += 1
            print(f"FAIL  read_json_reply({nothing!r}) raised {type(exc).__name__}, expected ValueError")
        else:
            failures += 1
            print(f"FAIL  read_json_reply({nothing!r}) did not raise")

    print(f"reply shapes: {7 + 4 - failures}/{7 + 4} checks passed")
    return failures


if __name__ == "__main__":
    total = check_parser() + check_cache_key() + check_relaxing() + check_reply_shapes()
    print("ALL CHECKS PASSED" if total == 0 else f"{total} CHECK(S) FAILED")
    sys.exit(1 if total else 0)
