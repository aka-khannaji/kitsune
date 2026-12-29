"""One-off backfill: embed every title that has no vector yet.

Run it once after a deploy, from the service shell or locally with DATABASE_URL
set:

    cd backend && python -m scripts.embed_titles

It is safe to run again: it only touches rows whose `embedding` is NULL, and
`--all` re-embeds everything (what you want after changing the provider or the
text a title is embedded as). Nothing in the app calls this on boot; a deploy
must not spend money or minutes embedding a catalogue that has not changed.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app import embeddings, vector_store
from app.db import SessionLocal
from app.models import Title


async def run(force: bool) -> int:
    chosen = embeddings.provider()
    print(f"provider: {chosen or 'hash (no key configured - not semantic)'}, dimensions {embeddings.dimensions()}")
    async with SessionLocal() as session:
        ok = await vector_store.ensure_schema(session)
        print(f"schema: {'ready' if ok else 'skipped (no pgvector)'}")
        if not ok:
            return 1

        rows = list((await session.execute(select(Title).order_by(Title.id))).scalars())
        if not force:
            rows = [row for row in rows if getattr(row, "embedding", None) is None]
        print(f"titles to embed: {len(rows)}")
        if not rows:
            return 0

        written = 0
        batch: list[Title] = []
        for row in rows:
            batch.append(row)
            if len(batch) == 16:
                written += await _embed_batch(session, batch)
                batch = []
        if batch:
            written += await _embed_batch(session, batch)
        print(f"vectors written: {written}")
    return 0


async def _embed_batch(session, rows: list[Title]) -> int:
    texts = [embeddings.title_text(row) for row in rows]
    vectors = embeddings.embed(texts)
    payload = {row.id: vector for row, vector in zip(rows, vectors)}
    count = await vector_store.save_vectors(session, payload)
    print(f"  {count} titles: {rows[0].title} ... {rows[-1].title}")
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Embed the catalogue for Ask.")
    parser.add_argument("--all", action="store_true", help="re-embed every title")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(run(args.all)))


if __name__ == "__main__":
    main()
