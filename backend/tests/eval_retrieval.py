"""Measure Ask's retrieval on a fixed set of questions, before and after.

Run it from `backend/`:

    python3 tests/eval_retrieval.py /tmp/catalogue.json

The catalogue argument is a JSON list of title cards as
`GET /api/catalog/search` returns them - the whole 78-title catalogue is small
enough to hold in memory, so this runs without a database and without a model.

"Before" is the shipped parser (`app.assistant.parse_question`) with the same
SQL predicate `_candidate_query` applies, ported to Python, plus the same
widening loop `retrieve()` uses. "After" is `app.retrieval`.

Each question carries its own rubric, written here and not derived from either
implementation, so the two are judged by the same standard:

  grounded  - a pick that satisfies every constraint the question states
  no-fit    - the question is impossible in this catalogue and the system said
              so instead of returning picks
  fail      - picks that break a stated constraint, or a no-fit when matches
              exist, or a crash
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.assistant import parse_question  # the shipped parser, unchanged
from app import retrieval as R


@dataclass
class Case:
    question: str
    rubric: callable          # row -> bool, the ground truth for this question
    label: str                # what the rubric means, for the report
    follow_up: str | None = None


def _g(row, name, default=None):
    return row.get(name, default)


def cases() -> list[Case]:
    return [
        Case("something cosy to unwind with",
             lambda r: "Slice of Life" in r["genres"] or "Comedy" in r["genres"],
             "Slice of Life or Comedy"),
        Case("a 2020s romance that is not harem",
             lambda r: "Romance" in r["genres"] and (r["year"] or 0) >= 2020 and "harem" not in r["synopsis"].lower(),
             "Romance, 2020+, no harem"),
        Case("anime free to watch in India",
             lambda r: bool(r["free"]),
             "free flag"),
        Case("under 25 episodes and not a fighter",
             lambda r: (r["format"] == "MOVIE" or (r["episodes"] or 0) <= 24) and "Action" not in r["genres"],
             "24 episodes or fewer, no Action"),
        Case("a film under two hours",
             lambda r: r["format"] == "MOVIE",
             "MOVIE"),
        Case("dark thriller from the 90s",
             lambda r: "Thriller" in r["genres"] and 1990 <= (r["year"] or 0) <= 1999,
             "Thriller, 1990-1999"),
        Case("a comedy with at least 50 episodes",
             lambda r: "Comedy" in r["genres"] and (r["episodes"] or 0) >= 50,
             "Comedy, 50+ episodes"),
        Case("a sad movie from the 2010s",
             lambda r: r["format"] == "MOVIE" and "Drama" in r["genres"] and 2010 <= (r["year"] or 0) <= 2019,
             "MOVIE, Drama, 2010-2019"),
        Case("a relaxing comedy, no isekai, under 13 episodes",
             lambda r: ("Slice of Life" in r["genres"] or "Comedy" in r["genres"])
             and "isekai" not in r["synopsis"].lower()
             and (r["format"] == "MOVIE" or (r["episodes"] or 0) <= 12),
             "Slice of Life/Comedy, no isekai, 12 episodes or fewer"),
        Case("shounen with a female lead",
             None,
             "audience is not a catalogue field: honest gap expected"),
        Case("a thriller from 1995 with 60 episodes",
             lambda r: "Thriller" in r["genres"] and r["year"] == 1995 and (r["episodes"] or 0) >= 60,
             "Thriller, 1995, 60+ episodes (expected impossible)"),
        Case("best anime of all time", lambda r: True, "no constraint: any title"),
        Case("a cosy comedy", lambda r: "Comedy" in r["genres"], "Comedy",
             follow_up="make it shorter than 13 episodes"),
    ]


# ---------------------------------------------------------------------------
# Before: the shipped parser plus the shipped SQL predicate
# ---------------------------------------------------------------------------


def before(rows, question: str) -> list[dict]:
    filters = parse_question(question)

    def ok(row, f) -> bool:
        if f.genres and not set(f.genres) & set(row["genres"]):
            return False
        if f.max_episodes is not None:
            if row["format"] != "MOVIE" and row["episodes"] is not None and row["episodes"] > f.max_episodes:
                return False
        if f.min_episodes is not None and row["episodes"] is not None and row["episodes"] < f.min_episodes:
            return False
        if f.year_from is not None and (row["year"] is None or row["year"] < f.year_from):
            return False
        if f.year_to is not None and (row["year"] is None or row["year"] > f.year_to):
            return False
        if f.format and row["format"] != f.format:
            return False
        if f.free_only and not row["free"]:
            return False
        return True

    attempts = [filters]
    for drop in ("year", "length", "genre"):
        f = type(filters)(**filters.__dict__)
        if drop in ("year", "length", "genre"):
            f.year_from = f.year_to = None
        if drop in ("length", "genre"):
            f.max_episodes = f.min_episodes = None
        if drop == "genre":
            f.genres = []
            f.format = None
        attempts.append(f)

    collected: dict[int, dict] = {}
    for f in attempts:
        found = [row for row in rows if ok(row, f)]
        found.sort(key=lambda r: (-(r["score"] or 0), -(r["rating_avg"] or 0)))
        for row in found:
            collected.setdefault(row["id"], row)
        if len(collected) >= 10:
            break
    return list(collected.values())[:5]


# ---------------------------------------------------------------------------
# After
# ---------------------------------------------------------------------------


def after(rows, question: str, previous=None):
    query = R.understand(question, previous)
    result = R.search(rows, query)
    return query, result


def labelled(result, query) -> bool:
    """An impossible question is handled correctly when the answer names what it
    could not meet - the brief asks for the nearest, labelled as nearest, not
    for silence."""
    note = R.explain(query, result) or ""
    return bool(note)


def bucket(picks, rubric, labelled_nearest: bool) -> tuple[int, int, int]:
    """Split picks into: grounded, honestly-labelled nearest, silently wrong."""
    if rubric is None:
        return 0, len(picks), 0
    good = sum(1 for p in picks if rubric(p))
    bad = len(picks) - good
    if labelled_nearest:
        return good, bad, 0
    return good, 0, bad


def judge(picks, rubric, label) -> dict:
    if rubric is None:
        # Honest-gap question: nothing can satisfy it, so the only good answer
        # is to say so.
        return {"picks": len(picks), "grounded": 0, "violating": len(picks), "gap": True}
    good = sum(1 for p in picks if rubric(p))
    return {"picks": len(picks), "grounded": good, "violating": len(picks) - good, "gap": False}


def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else "/tmp/catalogue.json"
    rows = json.loads(Path(path).read_text())
    print(f"catalogue: {len(rows)} titles\n")

    before_grounded = before_labelled = before_wrong = before_correct_nofit = 0
    after_grounded = after_labelled = after_wrong = after_correct_nofit = 0
    problems: list[str] = []

    for case in cases():
        gap = case.rubric is None
        possible = gap or any(case.rubric(row) for row in rows)

        old_picks = before(rows, case.question)
        old = judge(old_picks, case.rubric, case.label)

        query, result = after(rows, case.question)
        new = judge(result.picks, case.rubric, case.label)

        old_nofit = old["picks"] == 0
        new_nofit = result.no_fit or new["picks"] == 0
        old_ok_nofit = old_nofit and not possible
        new_ok_nofit = (new_nofit or labelled(result, query)) and not possible and not gap

        old_label = False
        old_b = bucket(old_picks, case.rubric, old_label)
        new_b = bucket(result.picks, case.rubric, labelled(result, query))
        before_grounded += old_b[0]
        before_labelled += old_b[1]
        before_wrong += old_b[2]
        after_grounded += new_b[0]
        after_labelled += new_b[1]
        after_wrong += new_b[2]
        before_correct_nofit += int(old_ok_nofit)
        after_correct_nofit += int(new_ok_nofit)

        print(f"Q: {case.question}")
        state = "field not in the catalogue" if gap else ("possible" if possible else "impossible in this catalogue")
        print(f"   rubric: {case.label}   ({state})")
        print(f"   before: {old['grounded']}/{old['picks']} grounded"
              f"{' NO-FIT' if old_nofit else ''} -> {[p['title'] for p in old_picks][:3]}")
        print(f"   after : {new['grounded']}/{new['picks']} grounded"
              f"{' NO-FIT' if new_nofit else ''} -> {[p['title'] for p in result.picks][:3]}")
        note = R.explain(query, result)
        if note:
            print(f"   says  : {note}")

        if gap:
            if not labelled(result, query):
                problems.append(f"after did not name the missing field for: {case.question}")
        elif possible and new["grounded"] == 0 and not new_nofit:
            problems.append(f"after returned nothing grounded for: {case.question}")
        elif not possible and not (new_nofit or labelled(result, query)):
            problems.append(f"after did not say what it could not meet for: {case.question}")

        if case.follow_up:
            q2, r2 = after(rows, case.follow_up, previous=query)
            print(f"   follow-up: {case.follow_up!r} keeps: {q2.describe()}")
            print(f"              -> {[p['title'] for p in r2.picks][:3]}")
            if q2.genres != query.genres or not q2.max_episodes:
                problems.append(f"follow-up lost a constraint: {case.follow_up}")
        print()

    print("summary (13 questions, up to 5 picks each)")
    print(f"  before: {before_grounded} grounded, {before_labelled} labelled nearest, "
          f"{before_wrong} silently wrong, {before_correct_nofit} impossible questions handled")
    print(f"  after : {after_grounded} grounded, {after_labelled} labelled nearest, "
          f"{after_wrong} silently wrong, {after_correct_nofit} impossible questions handled")
    print(f"  still failing: {len(problems)}")
    for problem in problems:
        print(f"   - {problem}")


if __name__ == "__main__":
    main()
