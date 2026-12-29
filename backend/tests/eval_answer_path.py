"""Measure the same 13 questions through the real answer path.

`ask_stream` needs a database and a model provider; this exercises the half of
it that does not - `assistant.fallback_answer`, which is now the same retrieval
the model path uses, with the same grounded reasons and the same honest label.
So the numbers here are what a viewer gets when the model is unavailable, and
they are produced by the shipped code, not a copy of it.

    python3 tests/eval_answer_path.py /tmp/catalogue.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import assistant
from tests.eval_retrieval import cases


class Row:
    """A catalogue card shaped like the `Title` rows the answer path reads."""

    def __init__(self, card: dict):
        self.id = card["id"]
        self.slug = card["slug"]
        self.title = card["title"]
        self.poster = (card.get("poster") or "").rsplit("/", 1)[-1] or None
        self.year = card.get("year")
        self.episodes = card.get("episodes")
        self.format = card.get("format")
        self.score = card.get("score")
        self.genres = list(card.get("genres") or [])
        self.tags = list(card.get("tags") or [])
        self.synopsis = card.get("synopsis") or ""
        self.free = bool(card.get("free"))


def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else "/tmp/catalogue.json"
    cards = json.loads(Path(path).read_text())
    rows = [Row(card) for card in cards]
    by_id = {row.id: row for row in rows}

    grounded = labelled = wrong = fallback = empty = 0
    weak: list[str] = []

    for case in cases():
        payload = assistant.fallback_answer(case.question, rows, {r.id for r in rows if r.free})
        picks = payload["picks"]
        if payload["mode"] == "fallback":
            fallback += 1
        if not picks:
            empty += 1
        note = payload.get("note") or ""
        # Judge against the question's rubric, exactly as the retrieval harness does.
        if case.rubric is None:
            labelled += len(picks)
            ok_note = "not recorded" in note
            print(f"Q: {case.question}\n   {len(picks)} picks, gap note: {note!r}")
            if not ok_note:
                weak.append(case.question)
            continue
        good = bad = 0
        for pick in picks:
            row = by_id[pick["id"]]
            if case.rubric({"id": row.id, "genres": row.genres, "year": row.year, "episodes": row.episodes,
                            "format": row.format, "free": row.free, "synopsis": row.synopsis}):
                good += 1
            else:
                bad += 1
        if bad and not note:
            wrong += bad
        else:
            labelled += bad
        grounded += good
        print(f"Q: {case.question}")
        print(f"   {good}/{len(picks)} grounded, note: {note!r}")
        print(f"   reasons: {[p['reason'] for p in picks[:2]]}")
        if good == 0 and picks:
            weak.append(case.question)

        if case.follow_up:
            second = assistant.fallback_answer(case.follow_up, rows, set(), previous=assistant.rag.understand(case.question))
            print(f"   follow-up {case.follow_up!r}: understood {second['understood']!r}, "
                  f"{len(second['picks'])} picks")

    print("\nsummary (13 questions through the shipped fallback path)")
    print(f"  grounded picks: {grounded}")
    print(f"  honestly labelled nearest: {labelled}")
    print(f"  silently wrong: {wrong}")
    print(f"  answers in fallback mode: {fallback}, empty answers: {empty}")
    print(f"  weak cases: {weak}")


if __name__ == "__main__":
    main()
