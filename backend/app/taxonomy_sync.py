"""Bring the titles table up to the taxonomy the browse page needs.

Two jobs, both idempotent:

  1. add the `demographics` and `tags` columns to an existing database (this
     project creates tables on boot instead of running migrations, so a column
     added to the model would otherwise be missing on a database that already
     has rows);
  2. fill them from AniList for any title that has no tags yet.

The second job only runs when something is missing, so a normal boot costs one
cheap count and nothing else. AniList is asked once per 50 titles.
"""
from __future__ import annotations

import httpx
from sqlalchemy import func, select, text, update

from .db import SessionLocal
from .models import Title
from .taxonomy import demographics_from_tags, tag_names

ANILIST_URL = "https://graphql.anilist.co"

COLUMNS = (
    "ALTER TABLE titles ADD COLUMN IF NOT EXISTS demographics VARCHAR(20)[] DEFAULT '{}'",
    "ALTER TABLE titles ADD COLUMN IF NOT EXISTS tags VARCHAR(40)[] DEFAULT '{}'",
)

QUERY = """
query($ids: [Int]) {
  Page(page: 1, perPage: 50) {
    media(id_in: $ids) {
      id
      format
      tags { name category }
    }
  }
}
"""


async def add_columns(conn) -> None:
    """Run inside the same engine.begin() that creates the tables."""
    for statement in COLUMNS:
        await conn.execute(text(statement))


async def _fetch_tags(ids: list[int]) -> dict[int, list[dict]]:
    out: dict[int, list[dict]] = {}
    async with httpx.AsyncClient(timeout=20.0, headers={"User-Agent": "kitsune/1.0"}) as client:
        for start in range(0, len(ids), 50):
            chunk = ids[start : start + 50]
            response = await client.post(ANILIST_URL, json={"query": QUERY, "variables": {"ids": chunk}})
            response.raise_for_status()
            for media in response.json()["data"]["Page"]["media"]:
                out[int(media["id"])] = media.get("tags") or []
    return out


async def backfill(limit_titles: int = 500) -> int:
    """Fill tags + demographics for titles that have none. Returns rows updated."""
    async with SessionLocal() as session:
        missing = list(
            (
                await session.execute(
                    select(Title.id, Title.source_id)
                    .where(func.coalesce(func.array_length(Title.tags, 1), 0) == 0)
                    .limit(limit_titles)
                )
            ).all()
        )
        if not missing:
            return 0

        by_source = {source_id: title_id for title_id, source_id in missing}
        wanted = []
        for source_id in by_source:
            try:
                wanted.append(int(source_id))
            except (TypeError, ValueError):
                continue
        if not wanted:
            return 0

        fetched = await _fetch_tags(wanted)
        updated = 0
        for anilist_id, tags in fetched.items():
            title_id = by_source.get(str(anilist_id))
            if title_id is None:
                continue
            await session.execute(
                update(Title)
                .where(Title.id == title_id)
                .values(tags=tag_names(tags), demographics=demographics_from_tags(tags))
            )
            updated += 1
        await session.commit()
        return updated
