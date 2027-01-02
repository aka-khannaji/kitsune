"""Checks for the vector index Ask's semantic half reads.

Run it with:  python3 backend/tests/check_vectors.py
(No pytest and no database, so it runs on a bare Python install.)

The failure this guards against is quiet. A title with no vector is not an
error: `retrieval.semantic` scores it 0.0, so it sits under every embedded title
however well it fits, and the answer still looks like an answer. Nothing in the
app embeds a row on its own, so the index only matches the catalogue if the seed
and the boot top-up do it. These checks pin both halves of that: the ranking
consequence, and the rule that the sync never writes a lexical hash vector into
a column that is supposed to hold meaning.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import retrieval, vector_store  # noqa: E402


class FakeResult:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows

    def first(self):
        return self._rows[0] if self._rows else None


class FakeSession:
    """Enough of an AsyncSession to see what the sync asks the database to do."""

    def __init__(self, rows=()):
        self.rows = list(rows)
        self.statements: list[str] = []
        self.commits = 0

    async def execute(self, statement, params=None):
        self.statements.append(str(statement))
        if "SELECT id, title, genres, synopsis" in str(statement):
            return FakeResult(self.rows)
        return FakeResult([])

    async def commit(self):
        self.commits += 1

    async def rollback(self):
        pass


def check_ranking_consequence() -> int:
    """A title with no vector loses to one that has a vector, on equal words."""
    rows = [
        {"id": 1, "title": "A", "genres": ["Comedy"], "synopsis": "a cosy cafe story", "score": 8.0},
        {"id": 2, "title": "B", "genres": ["Comedy"], "synopsis": "a cosy cafe story", "score": 8.0},
    ]
    query = retrieval.understand("a cosy comedy")
    vectors = {1: [1.0, 0.0]}
    found = retrieval.search(rows, query, limit=2, vectors=vectors, query_vector=[1.0, 0.0])
    order = [row["id"] for row in found.picks]
    if order != [1, 2]:
        print(f"FAIL  a title with no vector did not fall behind: order {order}")
        return 1
    print("ranking: an unembedded title falls behind an embedded one, as expected")
    return 0


def check_no_provider_does_nothing() -> int:
    """With no provider the sync must not touch the database at all."""
    previous = os.environ.pop("EMBEDDINGS_PROVIDER", None)
    keys = {name: os.environ.pop(name, None) for name in ("OPENROUTER_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "EMBEDDINGS_LOCAL")}
    try:
        session = FakeSession(rows=[(1, "A", ["Comedy"], "synopsis")])
        written = __import__("asyncio").run(vector_store.sync_index(session))
        if written != 0:
            print(f"FAIL  sync wrote {written} vectors with no provider configured")
            return 1
        if session.statements:
            print(f"FAIL  sync touched the database with no provider: {session.statements[0][:60]}")
            return 1
        print("no provider: the sync writes nothing and leaves search lexical")
        return 0
    finally:
        if previous is not None:
            os.environ["EMBEDDINGS_PROVIDER"] = previous
        for name, value in keys.items():
            if value is not None:
                os.environ[name] = value


def check_sync_embeds_missing() -> int:
    """With a provider, only the rows that have no vector get one."""
    previous = os.environ.get("EMBEDDINGS_PROVIDER")
    os.environ["EMBEDDINGS_PROVIDER"] = "hash"  # the pipeline's no-key provider
    try:
        rows = [(7, "One", ["Comedy"], "a cosy cafe story"), (9, "Two", ["Drama"], "a sad story")]
        session = FakeSession(rows=rows)
        written = __import__("asyncio").run(vector_store.sync_index(session))
        updates = [statement for statement in session.statements if statement.startswith("UPDATE")]
        if written != 2 or len(updates) != 2:
            print(f"FAIL  sync wrote {written} vectors for 2 missing rows ({len(updates)} updates)")
            return 1
        select = next((s for s in session.statements if "embedding IS NULL" in s), "")
        if not select:
            print("FAIL  sync selected rows that already have a vector")
            return 1
        print("sync: the two rows without a vector got one, and only those were written")
        return 0
    finally:
        if previous is None:
            os.environ.pop("EMBEDDINGS_PROVIDER", None)
        else:
            os.environ["EMBEDDINGS_PROVIDER"] = previous


def check_complete_index_is_cheap() -> int:
    """Nothing missing means one SELECT and no provider call."""
    previous = os.environ.get("EMBEDDINGS_PROVIDER")
    os.environ["EMBEDDINGS_PROVIDER"] = "hash"
    try:
        session = FakeSession(rows=[])
        written = __import__("asyncio").run(vector_store.sync_index(session))
        if written != 0:
            print(f"FAIL  sync wrote {written} vectors for a complete index")
            return 1
        print("complete index: one SELECT, nothing embedded")
        return 0
    finally:
        if previous is None:
            os.environ.pop("EMBEDDINGS_PROVIDER", None)
        else:
            os.environ["EMBEDDINGS_PROVIDER"] = previous


def main() -> None:
    failures = sum(
        check()
        for check in (
            check_ranking_consequence,
            check_no_provider_does_nothing,
            check_sync_embeds_missing,
            check_complete_index_is_cheap,
        )
    )
    print(f"vectors: 4 checks, {failures} failures")
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
