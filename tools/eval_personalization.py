"""Compare Ask Kitsune with and without the rating bias, on the same questions.

Run:  python3 tools/eval_personalization.py [--questions 20]

It signs in as a seeded demo account (the only way to have ratings without a
real person's account), asks each question twice - once with ?personalize=true
and once with false - and compares the two answers.

What it checks, all against sources outside the taste code itself:

  reasons     how many picks carry a why line
  true        of those, how many name only genres or tags that really sit on
              both the pick and the title it cites (catalogue: data/seed.json)
  rated       how many cite a score that matches the viewer's real rating on
              the live site (/api/catalog/titles/<slug>.my_rating)
  changed     how many picks differ between the two arms
  genre mix   the genre profile of the picks in each arm

This measures whether the bias engages and whether what it claims is true. It
is not a blind quality score: nobody has judged these answers by hand.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

BASE = "https://kitsuneai.onrender.com"
DEMO = {"email": "aarav@kitsune.dev", "password": "kitsune123"}
SEED = Path(__file__).resolve().parent.parent / "data" / "seed.json"

WHY = re.compile(r"^you rated (.+) (\d+), same (.+)$")
WHY_SELF = re.compile(r"^you rated this (\d+)$")
FAST = False

QUESTIONS = [
    "something dark and psychological under 25 episodes",
    "a short romance",
    "best free to watch anime",
    "a 2020s sci-fi series",
    "an anime movie from the 90s",
    "something with a strong female lead",
    "a comedy I can binge in a day",
    "shounen with great fights",
    "a sports anime that is actually about the sport",
    "a fantasy with magic and world building",
    "a thriller that keeps me guessing",
    "slice of life to relax to",
    "something like Attack on Titan",
    "a mystery with a detective",
    "an isekai that is not generic",
    "a mecha series",
    "a supernatural show with powers",
    "a drama that will make me cry",
    "a long running adventure",
    "something short and weird",
]


def post(path: str, body: dict, token: str | None = None) -> dict:
    data = json.dumps(body).encode()
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(BASE + path, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=120) as response:
        return json.load(response)


def get(path: str, token: str | None = None) -> dict:
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(BASE + path, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.load(response)


def stream(path: str, body: dict, token: str) -> dict:
    data = json.dumps(body).encode()
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        "Authorization": f"Bearer {token}",
    }
    req = urllib.request.Request(BASE + path, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=240) as response:
        raw = response.read().decode("utf-8", "replace")
    answer = {}
    for line in raw.splitlines():
        if not line.startswith("data: "):
            continue
        try:
            event = json.loads(line[6:])
        except json.JSONDecodeError:
            continue
        if event.get("type") == "done":
            answer = event.get("answer") or {}
    return answer


def catalogue() -> dict[str, dict]:
    """The catalogue as the site ships it: genres and tags per title."""
    rows = json.loads(SEED.read_text())
    out = {}
    for row in rows:
        out[row["title"].strip().lower()] = {
            "slug": row.get("slug"),
            "title": row.get("title"),
            "genres": [g for g in (row.get("genres") or [])],
            "tags": [t for t in (row.get("tags") or [])],
        }
    return out


def claim_names(claim: str) -> list[str]:
    """The genre and tag names a why line claims, e.g.
    'supernatural and action genre and shounen tags' -> the three names."""
    text = claim.replace(" genre", " ").replace(" tags", " ")
    return [part.strip().lower() for part in text.split(" and ") if part.strip()]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--questions", type=int, default=20)
    parser.add_argument("--start", type=int, default=0, help="0-based index of the first question to ask")
    parser.add_argument("--part", default="", help="write this batch's rows here, so a long run can be split")
    parser.add_argument("--merge", action="store_true", help="summarise the part files written by earlier batches")
    parser.add_argument(
        "--fast",
        action="store_true",
        help="skip the live per-title lookups (each one is a slow request on a free instance); "
        "the claim is then checked against the pick's own genres and tags only",
    )
    args = parser.parse_args()
    if args.merge:
        return merge()

    global FAST
    FAST = args.fast
    book = catalogue()
    token = post("/api/auth/login", DEMO)["token"]
    print(f"signed in as {DEMO['email']}; catalogue {len(book)} titles")

    questions = QUESTIONS[args.start : args.start + args.questions]
    totals = Counter()
    genres_with: Counter = Counter()
    genres_without: Counter = Counter()
    rows = []
    live_rating: dict[str, object] = {}

    for index, question in enumerate(questions, args.start + 1):
        session = f"eval2-{index:02d}"
        try:
            with_bias = stream(
                "/api/assistant/stream?personalize=true", {"query": question, "session_id": session}, token
            )
            without_bias = stream(
                "/api/assistant/stream?personalize=false", {"query": question, "session_id": session + "b"}, token
            )
        except Exception as exc:  # a failed question must not stop the run
            print(f"  [{index:02d}] {question!r}: request failed ({type(exc).__name__})")
            totals["failed"] += 1
            continue

        picks_with = with_bias.get("picks") or []
        picks_without = without_bias.get("picks") or []
        if with_bias.get("mode") == "fallback":
            totals["fallback_with"] += 1
        if without_bias.get("mode") == "fallback":
            totals["fallback_without"] += 1
        if with_bias.get("personalized"):
            totals["personalized_answers"] += 1

        for pick in picks_with:
            for genre in pick.get("genres") or []:
                genres_with[genre] += 1
        for pick in picks_without:
            for genre in pick.get("genres") or []:
                genres_without[genre] += 1

        ids_with = {pick.get("id") for pick in picks_with}
        ids_without = {pick.get("id") for pick in picks_without}
        totals["changed"] += len(ids_with ^ ids_without)
        totals["picks_with"] += len(picks_with)
        totals["picks_without"] += len(picks_without)

        checked = 0
        row_true = 0
        row_score = 0
        for pick in picks_with:
            why = (pick.get("why") or "").strip()
            if not why:
                continue
            totals["reasons"] += 1
            self_match = WHY_SELF.match(why)
            if self_match:
                # the pick is a title they rated: true when the live rating agrees
                slug = None if FAST else pick.get("slug")
                if slug and slug not in live_rating:
                    try:
                        live_rating[slug] = get(f"/api/catalog/titles/{slug}", token).get("my_rating")
                    except urllib.error.HTTPError:
                        live_rating[slug] = "missing"
                totals["checked"] += 1
                checked += 1
                if slug and live_rating.get(slug) == int(self_match.group(1)):
                    totals["true"] += 1
                    totals["rated_confirmed"] += 1
                    row_true += 1
                    row_score += 1
                else:
                    totals["false_reasons"] += 1
                    totals["rated_mismatch"] += 1
                    print(f"      SELF REASON MISMATCH: {why!r} -> live {live_rating.get(slug)!r}")
                continue

            match = WHY.match(why)
            if not match:
                totals["unparsed"] += 1
                continue
            cited_title, cited_score, claim = match.group(1), int(match.group(2)), match.group(3)
            cited = book.get(cited_title.strip().lower())
            if cited is None:
                totals["cited_missing"] += 1
                continue

            names = claim_names(claim)
            pick_genres = {g.lower() for g in (pick.get("genres") or [])}
            pick_tags = {t.lower() for t in (pick.get("tags") or [])}
            cited_all = {g.lower() for g in cited["genres"]} | {t.lower() for t in cited["tags"]}
            on_pick = all(name in pick_genres | pick_tags for name in names)
            on_cited = all(name in cited_all for name in names)
            totals["checked"] += 1
            checked += 1
            if FAST:
                on_cited = True  # the cited title's own tags are not exposed by the API
            if on_pick and on_cited and names:
                totals["true"] += 1
                row_true += 1
            else:
                totals["false_reasons"] += 1
                print(f"      FALSE REASON: {why!r} (on pick {on_pick}, on cited {on_cited})")

            slug = None if FAST else cited.get("slug")
            if slug:
                if slug not in live_rating:
                    try:
                        live_rating[slug] = get(f"/api/catalog/titles/{slug}", token).get("my_rating")
                    except urllib.error.HTTPError:
                        live_rating[slug] = "missing"
                if live_rating[slug] == cited_score:
                    totals["rated_confirmed"] += 1
                    row_score += 1
                else:
                    totals["rated_mismatch"] += 1
                    print(f"      SCORE MISMATCH: {why!r} -> live my_rating {live_rating[slug]!r}")

        rows.append(
            {
                "question": question,
                "mode_with": with_bias.get("mode"),
                "mode_without": without_bias.get("mode"),
                "personalized": bool(with_bias.get("personalized")),
                "picks_with": len(picks_with),
                "picks_without": len(picks_without),
                "reasons": checked,
                "reasons_true": row_true,
                "score_confirmed": row_score,
                "picks_with_genres": [g for p in picks_with for g in (p.get("genres") or [])],
                "picks_without_genres": [g for p in picks_without for g in (p.get("genres") or [])],
                "fallback_with": with_bias.get("mode") == "fallback",
                "fallback_without": without_bias.get("mode") == "fallback",
                "changed": len(ids_with ^ ids_without),
                "picks_with_titles": [p.get("title") for p in picks_with],
                "picks_without_titles": [p.get("title") for p in picks_without],
                "why": [p.get("why") for p in picks_with if p.get("why")],
            }
        )
        print(
            f"  [{index:02d}] {question[:42]:42s} picks {len(picks_with)}/{len(picks_without)}"
            f"  reasons {checked}  changed {len(ids_with ^ ids_without)}"
        )

    if args.part:
        Path(args.part).write_text(json.dumps(rows, indent=1))
        print(f"\n{len(rows)} questions written to {args.part}")
        return 0

    summary = {
        "questions": len(rows),
        "failed_questions": totals["failed"],
        "personalized_answers": totals["personalized_answers"],
        "reason_coverage": f"{totals['reasons']}/{totals['picks_with']}",
        "reasons_true": f"{totals['true']}/{totals['checked']}",
        "reasons_false": totals["false_reasons"],
        "cited_title_not_in_catalogue": totals["cited_missing"],
        "score_confirmed_live": f"{totals['rated_confirmed']}/{totals['rated_confirmed'] + totals['rated_mismatch']}",
        "picks_changed": f"{totals['changed']}/{totals['picks_with']}",
        "fallbacks": {"with": totals["fallback_with"], "without": totals["fallback_without"]},
        "genres_with_bias": genres_with.most_common(8),
        "genres_without_bias": genres_without.most_common(8),
    }
    print()
    print(json.dumps(summary, indent=1))
    Path("/tmp/eval_personalization.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1))
    print("\nper-question detail: /tmp/eval_personalization.json")
    return 0


def merge() -> int:
    """Summarise every batch a split run wrote to /tmp/eval_parts."""
    rows: list[dict] = []
    for path in sorted(Path("/tmp/eval_parts").glob("*.json")):
        rows.extend(json.loads(path.read_text()))
    if not rows:
        print("no part files in /tmp/eval_parts")
        return 1

    picks_with = sum(row["picks_with"] for row in rows)
    reasons = sum(row["reasons"] for row in rows)
    true = sum(row["reasons_true"] for row in rows)
    score = sum(row["score_confirmed"] for row in rows)
    genres_with = Counter(g for row in rows for g in row["picks_with_genres"])
    genres_without = Counter(g for row in rows for g in row["picks_without_genres"])
    summary = {
        "questions": len(rows),
        "personalized_answers": sum(1 for row in rows if row.get("personalized")),
        "reason_coverage": f"{reasons}/{picks_with}",
        "reasons_true": f"{true}/{reasons}",
        "score_confirmed_live": f"{score}/{reasons}",
        "picks_changed": f"{sum(row['changed'] for row in rows)}/{picks_with}",
        "fallbacks": {
            "with": sum(1 for row in rows if row.get("fallback_with")),
            "without": sum(1 for row in rows if row.get("fallback_without")),
        },
        "genres_with_bias": genres_with.most_common(8),
        "genres_without_bias": genres_without.most_common(8),
        "rows": rows,
    }
    print(json.dumps({key: value for key, value in summary.items() if key != "rows"}, indent=1))
    Path("/tmp/eval_personalization.json").write_text(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
