"""Import a real catalogue from AniList, then embed it.

    cd backend && python -m scripts.import_anilist --dry-run     # fetch only, no writes
    cd backend && python -m scripts.import_anilist --target 2000  # fetch, upsert, embed

Why this exists: `data/seed.json` is 78 titles, which is a demo, not a
catalogue. Ask answers from what it can see, so the size of the catalogue is
the ceiling on how good its picks can be. This pulls the popular and
well-regarded part of AniList instead of everything: a catalogue padded with
obscure entries makes the picks worse, not better.

What it carries is what the Ask path actually reads - the title in all three
spellings, year, format, episodes, duration, genres, synopsis, average score,
popularity, the main studio, plus the artwork URLs the cards show. It also
fills `buckets` from AniList's own sort orders (trending, popular, top,
seasonal, classics), because the home rails read that column and a title with
no bucket appears on no rail.

AniList's public GraphQL API needs no key. It allows about 30 requests a
minute, so the fetch paces itself. The import is idempotent: titles are matched
on (source, source_id) and updated in place, so running it again does not
duplicate the catalogue.

Embedding runs through `vector_store.sync_index`, the same path a seed and a
boot use, so the semantic half of Ask's hybrid search covers every imported
title as soon as the import finishes. `--dry-run` reports the token estimate
before any embedding call is made.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import pathlib
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from sqlalchemy import select

from app import embeddings, vector_store

API = "https://graphql.anilist.co"
HEADERS = {
    "User-Agent": "KitsunePortfolio/1.0 (catalogue import)",
    "Content-Type": "application/json",
    "Accept": "application/json",
}
PAGE_SIZE = 50
PAUSE_SECONDS = 2.6  # AniList allows ~30 requests a minute

MEDIA = """
id idMal
title { romaji english native }
description(asHtml: false)
coverImage { extraLarge large color }
bannerImage
genres
averageScore popularity favourites
episodes duration status format season seasonYear
startDate { year }
studios(isMain: true) { nodes { name } }
trailer { id site }
"""

QUERY = """
query ($page: Int, $perPage: Int, $sort: [MediaSort]) {
  Page(page: $page, perPage: $perPage) {
    pageInfo { hasNextPage }
    media(type: ANIME, isAdult: false, sort: $sort, format_not_in: [MUSIC]) {
      %s
    }
  }
}
""" % MEDIA

BUCKET_SORTS = {
    "trending": "TRENDING_DESC",
    "popular": "POPULARITY_DESC",
    "top": "SCORE_DESC",
    "classics": "FAVOURITES_DESC",
}


def post(query: str, variables: dict, tries: int = 6) -> dict:
    """One AniList request, waiting out a rate limit instead of failing.

    AniList allows about 30 requests a minute and answers 429 with a reset
    header when that is exceeded. A 429 is not a reason to lose the whole
    import: it is a reason to wait for the window. Every other error is retried
    with a short backoff and then raised.
    """
    body = json.dumps({"query": query, "variables": variables}).encode()
    last: Exception | None = None
    for attempt in range(tries):
        try:
            request = urllib.request.Request(API, data=body, headers=HEADERS)
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode())
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code == 429:
                wait = 65.0
                for header in ("Retry-After", "X-RateLimit-Reset"):
                    value = exc.headers.get(header) if exc.headers else None
                    if value and value.isdigit():
                        wait = max(5.0, min(120.0, float(value)))
                        break
                print(f"  AniList rate limit, waiting {int(wait)}s", flush=True)
                time.sleep(wait)
                continue
            time.sleep(2.0 * (attempt + 1))
        except Exception as exc:  # noqa: BLE001 - retried, then raised
            last = exc
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(f"AniList request failed: {last}")


CACHE = pathlib.Path("/tmp/kitsune-anilist-pages.json")


def _cache() -> dict:
    try:
        return json.loads(CACHE.read_text())
    except Exception:
        return {}


def page(sort: str, number: int) -> tuple[list[dict], bool]:
    key = f"{sort}:{number}"
    cached = _cache().get(key)
    if cached:
        return cached["media"], cached["more"]
    payload = post(QUERY, {"page": number, "perPage": PAGE_SIZE, "sort": [sort]})
    data = payload.get("data") or {}
    block = (data.get("Page") or {})
    media = list(block.get("media") or [])
    more = bool((block.get("pageInfo") or {}).get("hasNextPage"))
    # A page already served is never asked for twice: an interrupted import
    # resumes from the pages on disk instead of spending the rate limit again.
    store = _cache()
    store[key] = {"media": media, "more": more}
    try:
        CACHE.write_text(json.dumps(store))
    except Exception:
        pass
    return media, more


def clean(text: str | None) -> str:
    if not text:
        return ""
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("&quot;", '"').replace("&amp;", "&").replace("&#039;", "'")
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:80]


@dataclass
class Catalogue:
    media: dict[int, dict] = field(default_factory=dict)
    buckets: dict[int, list[str]] = field(default_factory=dict)

    def add(self, item: dict, bucket: str | None = None) -> None:
        media_id = int(item["id"])
        self.media.setdefault(media_id, item)
        if bucket:
            names = self.buckets.setdefault(media_id, [])
            if bucket not in names:
                names.append(bucket)


def fetch(target: int) -> Catalogue:
    """The popular and well-regarded part of AniList, plus its rail buckets."""
    catalogue = Catalogue()

    # Rail buckets first: a title on a rail is also a title worth importing.
    for bucket, sort in BUCKET_SORTS.items():
        for number in (1, 2, 3):
            items, more = page(sort, number)
            for item in items:
                catalogue.add(item, bucket)
            if not more:
                break
            time.sleep(PAUSE_SECONDS)

    # The bulk of the catalogue: most popular first, then the highest rated,
    # which is where acclaimed older shows that are no longer popular live.
    # Popularity carries the bulk; the score pass tops it up with acclaimed
    # shows that are no longer popular, which popularity alone never reaches.
    for sort, ceiling in (("POPULARITY_DESC", int(target * 0.6)), ("SCORE_DESC", target)):
        number = 1
        while len(catalogue.media) < ceiling:
            items, more = page(sort, number)
            for item in items:
                catalogue.add(item)
            print(f"  {sort} page {number}: {len(catalogue.media)} titles so far", flush=True)
            if not more:
                break
            number += 1
            time.sleep(PAUSE_SECONDS)

    # A season bucket for the current season, so "New this season" is not empty.
    this_year = time.gmtime().tm_year
    season = "WINTER"
    for name, months in (("WINTER", (1, 2, 3)), ("SPRING", (4, 5, 6)), ("SUMMER", (7, 8, 9)), ("FALL", (10, 11, 12))):
        if time.gmtime().tm_mon in months:
            season = name
    query = QUERY.replace(
        "query ($page: Int, $perPage: Int, $sort: [MediaSort])",
        "query ($page: Int, $perPage: Int, $sort: [MediaSort], $season: MediaSeason, $year: Int)",
    ).replace("sort: $sort,", "sort: $sort, season: $season, seasonYear: $year,")
    payload = post(
        query,
        {"page": 1, "perPage": PAGE_SIZE, "sort": ["POPULARITY_DESC"], "season": season, "year": this_year},
    )
    for item in ((payload.get("data") or {}).get("Page") or {}).get("media") or []:
        catalogue.add(item, "seasonal")

    return catalogue


def row_from(item: dict, buckets: list[str]) -> dict:
    titles = item.get("title") or {}
    cover = item.get("coverImage") or {}
    studios = [node["name"] for node in ((item.get("studios") or {}).get("nodes") or []) if node.get("name")]
    year = item.get("seasonYear") or ((item.get("startDate") or {}).get("year"))
    score = item.get("averageScore")
    name = titles.get("english") or titles.get("romaji") or titles.get("native") or f"AniList {item['id']}"
    return {
        "source": "anilist",
        "source_id": str(item["id"]),
        "slug": f"{slugify(name)}-{item['id']}",
        "title": name[:240],
        "title_romaji": (titles.get("romaji") or None),
        "title_native": (titles.get("native") or None),
        "synopsis": clean(item.get("description"))[:4000],
        "poster": cover.get("extraLarge") or cover.get("large"),
        "banner": item.get("bannerImage"),
        "accent": cover.get("color"),
        "genres": item.get("genres") or [],
        "studios": studios,
        "score": round(score / 10.0, 2) if score else None,
        "episodes": item.get("episodes"),
        "duration": item.get("duration"),
        "status": item.get("status"),
        "format": item.get("format"),
        "season": item.get("season"),
        "year": year,
        "popularity": item.get("popularity"),
        "trailer": item.get("trailer") or None,
        "buckets": buckets,
    }


async def upsert(rows: list[dict], embed: bool = True, attempts: int = 2) -> tuple[int, int]:
    """Write the rows, then embed them.

    The fetch takes minutes, and Neon closes a connection that sits idle that
    long, so the first write landed on a closed socket ("InterfaceError:
    connection is closed"). The pool is rebuilt before writing and the whole
    write is tried again once; the rows are matched on (source, source_id), so
    a retry updates rather than duplicates.
    """
    from app.db import SessionLocal, engine
    from app.models import Title

    last: Exception | None = None
    for attempt in range(attempts):
        try:
            await engine.dispose()  # a fresh connection, not one that idled through the fetch
            return await _upsert_once(rows, embed, SessionLocal, Title)
        except Exception as exc:  # noqa: BLE001 - retried, then raised
            last = exc
            print(f"catalogue write failed ({type(exc).__name__}: {exc}), retrying", flush=True)
    raise RuntimeError(f"catalogue write failed: {last}")


async def _upsert_once(rows: list[dict], embed: bool, SessionLocal, Title) -> tuple[int, int]:
    created = updated = 0
    async with SessionLocal() as session:
        existing = {
            str(title.source_id): title
            for title in (await session.execute(select(Title).where(Title.source == "anilist"))).scalars()
        }
        for row in rows:
            title = existing.get(row["source_id"])
            if title is None:
                session.add(Title(**row))
                created += 1
                continue
            for field_name, value in row.items():
                setattr(title, field_name, value)
            updated += 1
        await session.commit()
        print(f"catalogue: {created} created, {updated} updated", flush=True)
        if not embed:
            print("vectors: skipped (rows only; the boot sync embeds them next boot)", flush=True)
            return created, updated
        embedded = await vector_store.sync_index(session, limit=100000)
        print(f"vectors: embedded {embedded} titles", flush=True)
    return created, updated


def token_estimate(rows: list[dict]) -> int:
    characters = sum(len(embeddings.title_text(row)) for row in rows)
    return characters // 4


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=int, default=2000, help="titles to aim for")
    parser.add_argument("--dry-run", action="store_true", help="fetch and report, write nothing")
    parser.add_argument("--no-embed", action="store_true", help="write the rows, leave embedding to the boot sync")
    parser.add_argument("--dump", default="", help="write the fetched rows as catalogue JSON (for the evals)")
    args = parser.parse_args()

    started = time.monotonic()
    catalogue = fetch(args.target)
    rows = [row_from(item, catalogue.buckets.get(int(item["id"]), [])) for item in catalogue.media.values()]
    with_synopsis = sum(1 for row in rows if len(row["synopsis"]) > 80)
    print(
        f"fetched {len(rows)} titles in {int(time.monotonic() - started)}s "
        f"({with_synopsis} with a usable synopsis, "
        f"{sum(1 for row in rows if row['buckets'])} on a rail)",
        flush=True,
    )
    tokens = token_estimate(rows)
    print(f"embedding estimate: {tokens:,} tokens for the whole catalogue", flush=True)

    if args.dump:
        cards = [
            {
                "id": number,
                "slug": row["slug"],
                "title": row["title"],
                "poster": row["poster"],
                "year": row["year"],
                "episodes": row["episodes"],
                "format": row["format"],
                "score": row["score"],
                "genres": row["genres"],
                "tags": [],
                "synopsis": row["synopsis"][:320],
                "rating_avg": 0.0,
                "rating_count": 0,
                "free": False,
                "duration_minutes": row["duration"],
            }
            for number, row in enumerate(rows, 1)
        ]
        pathlib.Path(args.dump).write_text(json.dumps(cards))
        print(f"dumped {len(cards)} catalogue cards to {args.dump}", flush=True)

    if args.dry_run:
        print("dry run: nothing written, nothing embedded", flush=True)
        return
    asyncio.run(upsert(rows, embed=not args.no_embed))


if __name__ == "__main__":
    main()
