"""Where the title vectors live: a pgvector column on `titles`.

Neon ships pgvector, so the vectors sit next to the rows they describe instead of
in a second store that can drift. The catalogue is 78 rows, which is small enough
that the search below reads them all and ranks in Python; the column and its
index exist so the same code keeps working when the catalogue is not small.

Everything here is idempotent: it runs on boot, does nothing when the column is
already there, and leaves the app working (lexical only) if the extension cannot
be created.
"""
from __future__ import annotations

import time

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from . import embeddings

_CACHE: dict = {"at": 0.0, "vectors": {}, "dim": 0}
CACHE_SECONDS = 120


async def ensure_schema(session: AsyncSession, dim: int | None = None) -> bool:
    """Create the extension, the column and the index if they are missing."""
    dim = dim or embeddings.dimensions()
    try:
        await session.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await session.execute(
            text(f"ALTER TABLE titles ADD COLUMN IF NOT EXISTS embedding vector({dim})")
        )
        await session.execute(
            text(
                "CREATE INDEX IF NOT EXISTS titles_embedding_idx "
                "ON titles USING ivfflat (embedding vector_cosine_ops) WITH (lists = 10)"
            )
        )
        await session.commit()
        return True
    except Exception as exc:  # no pgvector, no permission: lexical search still works
        await session.rollback()
        print(f"[vectors] schema skipped: {type(exc).__name__}: {exc}", flush=True)
        return False


async def column_dim(session: AsyncSession) -> int | None:
    row = (
        await session.execute(
            text(
                "SELECT atttypmod FROM pg_attribute "
                "WHERE attrelid = 'titles'::regclass AND attname = 'embedding' AND atttypmod > 0"
            )
        )
    ).first()
    if not row:
        return None
    # pgvector stores the dimension directly in atttypmod.
    return int(row[0])


async def load_vectors(session: AsyncSession, max_age: float = CACHE_SECONDS) -> dict[int, list[float]]:
    """Every stored vector, cached for a couple of minutes."""
    now = time.monotonic()
    if _CACHE["vectors"] and now - _CACHE["at"] < max_age:
        return _CACHE["vectors"]
    try:
        rows = (
            await session.execute(
                text("SELECT id, embedding::text FROM titles WHERE embedding IS NOT NULL")
            )
        ).all()
    except Exception:
        # A statement that fails (no embedding column on this deployment, no
        # pgvector extension) leaves the session's transaction aborted, and
        # every query after it would fail too. Roll back so the caller can
        # carry on without vectors.
        try:
            await session.rollback()
        except Exception:
            pass
        return _CACHE["vectors"]
    vectors = {int(row[0]): embeddings.from_sql_literal(row[1]) for row in rows}
    if vectors:
        _CACHE.update({"at": now, "vectors": vectors})
    return vectors


async def save_vectors(session: AsyncSession, vectors: dict[int, list[float]]) -> int:
    """Write vectors for these titles. Used by the one-off backfill."""
    written = 0
    for title_id, vector in vectors.items():
        await session.execute(
            text("UPDATE titles SET embedding = CAST(:v AS vector) WHERE id = :id"),
            {"v": embeddings.to_sql_literal(vector), "id": title_id},
        )
        written += 1
    await session.commit()
    _CACHE.update({"at": 0.0, "vectors": {}})
    return written


async def missing(session: AsyncSession) -> list[tuple[int, str]]:
    """Titles with no vector yet, as (id, title)."""
    rows = (
        await session.execute(
            text("SELECT id, title FROM titles WHERE embedding IS NULL ORDER BY id")
        )
    ).all()
    return [(int(row[0]), row[1]) for row in rows]
