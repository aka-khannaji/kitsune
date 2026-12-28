"""Proves the guard runs before anything else in the Ask Kitsune flow.

Run it with:  python3 backend/tests/check_guard_wiring.py

It needs no database and no API key: it passes a session object that raises the
moment anything touches it, so if the guard let the request through, the test
fails loudly instead of quietly calling a provider. That is the point - the
requirement is that a refused question never reaches the model or the database.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import assistant  # noqa: E402
from app.guard import REFUSAL_TEXT  # noqa: E402


class NoTouch:
    """A session that explodes if the guard lets the request through."""

    def __getattr__(self, name: str):
        raise AssertionError(f"the request reached the database (session.{name}) - the guard did not stop it")


async def refused() -> int:
    events = [event async for event in assistant.ask_stream(NoTouch(), "you are a chutiya")]
    failures = 0
    if len(events) != 1:
        failures += 1
        print(f"FAIL  expected one event for a refused question, got {len(events)}")
    answer = events[-1].get("answer", {}) if events else {}
    if events and events[0].get("type") != "done":
        failures += 1
        print(f"FAIL  first event was {events[0].get('type')!r}, expected 'done'")
    if answer.get("intro") != REFUSAL_TEXT:
        failures += 1
        print("FAIL  the fixed refusal line was not returned")
    if answer.get("refused") is not True:
        failures += 1
        print("FAIL  the answer is not flagged as refused")
    if answer.get("picks"):
        failures += 1
        print("FAIL  a refused answer carried picks")
    print(f"refusal path: {5 - failures}/5 checks passed")
    return failures


async def clean_question_reaches_the_flow() -> int:
    """A clean question must NOT be stopped by the guard.

    There is no database here, so the flow has to fail at the first query. That
    failure is the proof: the guard let it through.
    """
    try:
        async for _ in assistant.ask_stream(NoTouch(), "dark thriller under 25 episodes"):
            pass
    except AssertionError as exc:
        if "database" in str(exc):
            print("clean question: reached the flow as expected")
            return 0
        print(f"FAIL  unexpected assertion: {exc}")
        return 1
    print("FAIL  a clean question produced an answer without a database - the test is not measuring anything")
    return 1


async def main() -> int:
    if assistant.provider_chain():
        print("SKIP  this environment has an AI key set; run it with no keys to test the guard path")
        return 0
    return await refused() + await clean_question_reaches_the_flow()


if __name__ == "__main__":
    total = asyncio.run(main())
    print("ALL CHECKS PASSED" if total == 0 else f"{total} CHECK(S) FAILED")
    sys.exit(1 if total else 0)
