"""AniList client: the tool the model calls to look outside our own catalogue.

AniList's public GraphQL endpoint needs no key. One search call takes the filters
the question implies (free text, genres, episode bounds, year, format, sort) and
returns a page of anime with everything the answer needs: title, year, episodes,
format, genres, score, plain-text synopsis, cover image, the AniList page URL and
the official streaming links.

Two rules live here rather than in the prompt:
  * every response is cached in Postgres for a few hours, so a repeated question
    costs one row read instead of a network call;
  * only links to known official services are ever returned. AniList is a
    database, not a streaming index, but a whitelist is the only way to be sure
    nothing unofficial reaches a page.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import AniListCache
from .ratelimit import TokenPacer

ENDPOINT = "https://graphql.anilist.co"
CACHE_HOURS = 6

# AniList's documented limit is 90 requests a minute, currently degraded to 30.
PACER = TokenPacer(30)

# Streaming services we are willing to link. Matched case-insensitively against
# the site name AniList reports.
OFFICIAL_SITES = (
    "crunchyroll", "netflix", "amazon prime video", "prime video", "hidive",
    "muse asia", "ani-one asia", "ani-one", "youtube", "disney+", "hulu",
    "bilibili", "jiohotstar", "hotstar", "zee5", "mx player", "apple tv",
    "viu", "wakanim", "adn", "laftel", "iqiyi", "retrocrush", "tubi",
)

# AniList rejects a query that passes null for some arguments ("Illegal operator
# and value combination"), so the query is assembled from the filters that are
# actually set. Each entry is (GraphQL argument, variable name, GraphQL type).
FIELDS = """
      id
      title { romaji english }
      seasonYear
      episodes
      format
      genres
      averageScore
      description(asHtml: false)
      coverImage { large }
      siteUrl
      externalLinks { site url type }
"""

MEDIA_ARGS = (
    ("search", "search", "String"),
    ("genre_in", "genres", "[String]"),
    ("episodes_lesser", "maxEpisodes", "Int"),
    ("episodes_greater", "minEpisodes", "Int"),
    ("seasonYear", "year", "Int"),
    ("format", "format", "MediaFormat"),
    ("sort", "sort", "[MediaSort]"),
)


def build_query(variables: dict) -> str:
    """One GraphQL document for exactly the filters this search uses."""
    declared, passed = [], []
    for argument, name, type_name in MEDIA_ARGS:
        if variables.get(name) in (None, "", []):
            continue
        declared.append(f"${name}: {type_name}")
        passed.append(f"{argument}: ${name}")
    declared.append("$perPage: Int")
    return (
        "query (" + ", ".join(declared) + ") {\n"
        "  Page(page: 1, perPage: $perPage) {\n"
        "    media(type: ANIME, isAdult: false, " + ", ".join(passed) + ") {"
        + FIELDS
        + "    }\n  }\n}"
    )


def official_links(links: list[dict] | None) -> list[dict]:
    """Keep only links to services on the whitelist."""
    kept = []
    for link in links or []:
        site = (link.get("site") or "").lower()
        if any(name in site for name in OFFICIAL_SITES) and link.get("url"):
            kept.append({"site": link["site"], "url": link["url"]})
    return kept[:4]


def plain_text(description: str | None) -> str:
    """AniList descriptions carry light HTML; the page shows plain text."""
    if not description:
        return ""
    text = description.replace("<br>", " ").replace("<br/>", " ").replace("<i>", "").replace("</i>", "")
    text = text.replace("<b>", "").replace("</b>", "")
    while "<" in text and ">" in text:
        start, end = text.find("<"), text.find(">")
        if end < start:
            break
        text = text[:start] + text[end + 1 :]
    return " ".join(text.split())


def normalise(media: dict) -> dict:
    title = media.get("title") or {}
    return {
        "anilist_id": media["id"],
        "title": title.get("english") or title.get("romaji") or "Untitled",
        "title_romaji": title.get("romaji"),
        "year": media.get("seasonYear"),
        "episodes": media.get("episodes"),
        "format": media.get("format"),
        "genres": media.get("genres") or [],
        "score": (media.get("averageScore") or 0) / 10 or None,
        "synopsis": plain_text(media.get("description"))[:400],
        "poster": (media.get("coverImage") or {}).get("large"),
        "url": media.get("siteUrl"),
        "official_links": official_links(media.get("externalLinks")),
    }


async def search_anime(
    session: AsyncSession,
    *,
    search: str | None = None,
    genres: list[str] | None = None,
    max_episodes: int | None = None,
    min_episodes: int | None = None,
    year: int | None = None,
    format: str | None = None,
    sort: str = "POPULARITY_DESC",
    per_page: int = 12,
) -> list[dict]:
    """One AniList search, cached. Returns [] when AniList says nothing or is down."""
    variables = {
        "search": search or None,
        "genres": genres or None,
        "maxEpisodes": max_episodes,
        "minEpisodes": min_episodes,
        "year": year,
        "format": format,
        "sort": [sort],
        "perPage": max(1, min(per_page, 25)),
    }
    key = json.dumps(variables, sort_keys=True)

    cached = (
        await session.execute(select(AniListCache).where(AniListCache.key == key))
    ).scalar_one_or_none()
    cutoff = datetime.now(timezone.utc) - timedelta(hours=CACHE_HOURS)
    if cached is not None and cached.created_at >= cutoff:
        return cached.payload

    if not await PACER.spend(1):
        return cached.payload if cached is not None else []

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            response = await client.post(
                ENDPOINT, json={"query": build_query(variables), "variables": variables}
            )
        if response.status_code != 200:
            raise RuntimeError(f"AniList returned {response.status_code}")
        body = response.json()
        if body.get("errors"):
            raise RuntimeError(str(body["errors"])[:200])
        media = body["data"]["Page"]["media"]
    except Exception as exc:  # down, rate limited, malformed
        print(f"[anilist] search failed: {type(exc).__name__}: {exc}", flush=True)
        return cached.payload if cached is not None else []

    results = [normalise(item) for item in media]
    if cached is None:
        session.add(AniListCache(key=key, payload=results))
    else:
        cached.payload = results
        cached.created_at = datetime.now(timezone.utc)
    await session.commit()
    return results
