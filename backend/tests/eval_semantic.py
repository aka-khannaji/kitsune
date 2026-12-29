"""Measure what the semantic layer actually changes.

Runs the same 13 questions twice over the whole catalogue: once with the lexical
score only, once with the stored vectors blended in. The vectors here are
computed locally with fastembed so the comparison needs no key and no database:

    pip install fastembed
    python tests/eval_semantic.py /tmp/catalogue.json

The counts that matter are the constraint counts (grounded / labelled / silently
wrong), which should not change - meaning must never buy a title past a rule -
and the picks themselves, which should read better for the mood questions.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import embeddings, retrieval as R
from tests.eval_retrieval import cases


def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else "/tmp/catalogue.json"
    rows = json.loads(Path(path).read_text())

    from fastembed import TextEmbedding

    model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
    vectors = {
        row["id"]: [float(value) for value in vector]
        for row, vector in zip(rows, model.embed([embeddings.title_text(row) for row in rows]))
    }
    print(f"catalogue: {len(rows)} titles, {len(vectors)} vectors\n")

    totals = {"lexical": [0, 0, 0], "hybrid": [0, 0, 0]}
    for case in cases():
        query = R.understand(case.question)
        lexical = R.search(rows, query, limit=5)
        query_vector = [float(value) for value in list(model.embed([case.question]))[0]]
        hybrid = R.search(rows, query, limit=5, vectors=vectors, query_vector=query_vector)

        print(case.question)
        print(f"  lexical: {[pick['title'] for pick in lexical.picks][:3]}")
        print(f"  hybrid : {[pick['title'] for pick in hybrid.picks][:3]}")

        for name, result in (("lexical", lexical), ("hybrid", hybrid)):
            note = R.explain(query, result) or ""
            good = bad = 0
            if case.rubric is not None:
                for pick in result.picks:
                    if case.rubric(pick):
                        good += 1
                    else:
                        bad += 1
            totals[name][0] += good
            if bad and not note:
                totals[name][2] += bad
            else:
                totals[name][1] += bad
        print()

    for name, (grounded, labelled, wrong) in totals.items():
        print(f"{name:8} grounded {grounded}, labelled nearest {labelled}, silently wrong {wrong}")


if __name__ == "__main__":
    main()
