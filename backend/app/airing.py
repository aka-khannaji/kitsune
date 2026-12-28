"""What airs when, for the titles this catalogue actually holds.

The catalogue is a fixed list of shows, and most of them finished years ago.
So the useful question is not "what is airing on all of AniList" but "which of
these shows has a new episode coming, and when is it here in India". That is
what this module answers.

Three rules keep it honest:

  * the only source is AniList's own airingSchedule for the ids in the
    catalogue - nothing is estimated or shifted;
  * a title with no schedule is not hidden and not guessed at: it is listed
    with the reason (finished, not yet released, no schedule published);
  * if AniList cannot be reached, the page says so and shows the last schedule
    it had, marked as such, rather than inventing episodes.

Times are converted to IST here, once, so the page never does timezone maths.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .anilist import ENDPOINT, PACER
from .models import AniListCache, Title

IST = timezone(timedelta(hours=5, minutes=30))
CACHE_KEY = "airing-schedule-v1"
CACHE_MINUTES = 30
CHUNK = 50  # AniList's page size for media(id_in: ...)
NEXT_UP = 8

QUERY = """
query($ids: [Int]) {
  Page(perPage: 50) {
    media(id_in: $ids, type: ANIME) {
      id
      status
      episodes
      format
      title { romaji english }
      endDate { year month day }
      nextAiringEpisode { airingAt episode }
      airingSchedule(notYetAired: true) { nodes { airingAt episode } }
    }
  }
}
"""


def _clock(moment: datetime) -> str:
    """'5:55 pm' - the site writes times in lower-case 12-hour form."""
    hour = moment.hour % 12 or 12
    suffix = "am" if moment.hour < 12 else "pm"
    return f"{hour}:{moment.minute:02d} {suffix}"


def _day_label(moment: datetime) -> str:
    return moment.strftime("%a %-d %b")


async def _fetch(ids: list[int]) -> dict[int, dict]:
    """AniList's schedule for these ids, keyed by AniList id."""
    out: dict[int, dict] = {}
    async with httpx.AsyncClient(timeout=20.0) as client:
        for start in range(0, len(ids), CHUNK):
            chunk = ids[start : start + CHUNK]
            if not await PACER.spend(1):
                raise RuntimeError("AniList pacer refused a slot")
            response = await client.post(ENDPOINT, json={"query": QUERY, "variables": {"ids": chunk}})
            if response.status_code != 200:
                raise RuntimeError(f"AniList returned {response.status_code}")
            body = response.json()
            if body.get("errors"):
                raise RuntimeError(str(body["errors"])[:200])
            for media in body["data"]["Page"]["media"]:
                out[int(media["id"])] = media
    return out


async def _schedule(session: AsyncSession, ids: list[int]) -> tuple[dict[int, dict], bool]:
    """The schedule, cached in Postgres. The flag says whether it is stale."""
    cached = (
        await session.execute(select(AniListCache).where(AniListCache.key == CACHE_KEY))
    ).scalar_one_or_none()
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=CACHE_MINUTES)
    if cached is not None and cached.created_at >= cutoff:
        return {int(key): value for key, value in (cached.payload or {}).items()}, False

    try:
        fresh = await _fetch(ids)
    except Exception as exc:  # down, rate limited, malformed
        print(f"[airing] AniList schedule failed: {type(exc).__name__}: {exc}", flush=True)
        if cached is not None:
            return {int(key): value for key, value in (cached.payload or {}).items()}, True
        return {}, False

    payload = {str(key): value for key, value in fresh.items()}
    if cached is None:
        session.add(AniListCache(key=CACHE_KEY, payload=payload))
    else:
        cached.payload = payload
        cached.created_at = datetime.now(timezone.utc)
    await session.commit()
    return fresh, False


def _ended(media: dict) -> str:
    end = media.get("endDate") or {}
    if not end.get("year"):
        return ""
    if end.get("month"):
        return datetime(end["year"], end["month"], end.get("day") or 1).strftime("ended %b %Y")
    return f"ended {end['year']}"


def _episode(title: Title, airing_at: int, episode: int, now: datetime) -> dict:
    moment = datetime.fromtimestamp(airing_at, IST)
    return {
        "slug": title.slug,
        "title": title.title,
        "poster": f"/media/{title.poster}" if title.poster else None,
        "episode": int(episode),
        "airing_at": int(airing_at),
        "day": moment.strftime("%Y-%m-%d"),
        "day_label": _day_label(moment),
        "time_label": _clock(moment),
        "airing_ist": f"{_day_label(moment)}, {_clock(moment)} IST",
        "countdown_seconds": int(airing_at - now.timestamp()),
    }


def _shape(rows, schedule: dict[int, dict], now: datetime, days: int, stale: bool) -> dict:
    today = now.astimezone(IST).date()
    window_start = datetime(today.year, today.month, today.day, tzinfo=IST)
    window_end = window_start + timedelta(days=days)

    days_out = [
        {
            "day": (window_start + timedelta(days=offset)).strftime("%Y-%m-%d"),
            "label": "Today"
            if offset == 0
            else "Tomorrow"
            if offset == 1
            else _day_label(window_start + timedelta(days=offset)),
            "episodes": [],
        }
        for offset in range(days)
    ]
    by_day = {entry["day"]: entry for entry in days_out}

    upcoming: list[dict] = []
    airing: list[dict] = []
    finished: list[dict] = []
    undated: list[dict] = []

    for title in rows:
        media = schedule.get(int(title.source_id)) if str(title.source_id).isdigit() else None
        if media is None:
            undated.append(
                {
                    "slug": title.slug,
                    "title": title.title,
                    "poster": f"/media/{title.poster}" if title.poster else None,
                    "status": title.status,
                    "episodes": title.episodes,
                    "note": "AniList has no schedule for this title",
                }
            )
            continue

        nodes = ((media.get("airingSchedule") or {}).get("nodes")) or []
        slots = sorted({(int(node["airingAt"]), int(node["episode"])) for node in nodes if node.get("airingAt")})
        next_slot = media.get("nextAiringEpisode")
        if next_slot and next_slot.get("airingAt"):
            pair = (int(next_slot["airingAt"]), int(next_slot["episode"]))
            if pair not in slots:
                slots = sorted(slots + [pair])
        slots = [pair for pair in slots if pair[0] >= now.timestamp() - 3600]

        for airing_at, episode in slots:
            entry = _episode(title, airing_at, episode, now)
            if entry["airing_at"] >= now.timestamp():
                upcoming.append(entry)
            if entry["day"] in by_day and entry["airing_at"] >= window_start.timestamp():
                by_day[entry["day"]]["episodes"].append(entry)

        status = media.get("status") or title.status
        next_episode = slots[0] if slots else None
        base = {
            "slug": title.slug,
            "title": title.title,
            "poster": f"/media/{title.poster}" if title.poster else None,
            "status": status,
            "episodes": media.get("episodes") or title.episodes,
            "next_episode": next_episode[1] if next_episode else None,
            "next_airing_at": next_episode[0] if next_episode else None,
            "next_airing_ist": datetime.fromtimestamp(next_episode[0], IST).strftime("%a %-d %b, ")
            + _clock(datetime.fromtimestamp(next_episode[0], IST))
            + " IST"
            if next_episode
            else None,
        }

        if status == "RELEASING":
            note = (
                f"Episode {next_episode[1]} airs {base['next_airing_ist']}"
                if next_episode
                else "Airing, but no episode date is announced"
            )
            airing.append({**base, "note": note})
        elif status == "NOT_YET_RELEASED":
            undated.append({**base, "note": "Not out yet, no air date announced"})
        elif status == "HIATUS":
            undated.append({**base, "note": "On hiatus"})
        else:
            count = base["episodes"]
            ended = _ended(media)
            # A film is one episode on paper; "1 episodes" reads like a bug, and
            # "Film" is what the page actually means.
            if (media.get("format") or getattr(title, "format", None)) in ("MOVIE", "SPECIAL"):
                length = "Film"
            elif count:
                length = f"{count} episode" if count == 1 else f"{count} episodes"
            else:
                length = ""
            note = " · ".join(part for part in (length, ended) if part)
            finished.append({**base, "note": note or "Finished"})

    for entry in days_out:
        entry["episodes"].sort(key=lambda item: item["airing_at"])
    upcoming.sort(key=lambda item: item["airing_at"])
    # One line per title: eight rows of the same show bury the rest of the
    # calendar. The week buckets above still list every episode.
    seen: set[str] = set()
    per_title = []
    for entry in upcoming:
        if entry["slug"] in seen:
            continue
        seen.add(entry["slug"])
        per_title.append(entry)
    upcoming = per_title
    airing.sort(key=lambda item: item.get("next_airing_at") or 9_999_999_999)
    finished.sort(key=lambda item: item["title"].lower())
    undated.sort(key=lambda item: item["title"].lower())

    week_count = sum(len(entry["episodes"]) for entry in days_out)
    note = None
    if week_count == 0:
        if upcoming:
            first = upcoming[0]
            note = (
                f"Nothing from the catalogue airs in the next {days} days. "
                f"The next episode is {first['title']}, episode {first['episode']}, "
                f"{first['airing_ist']}."
            )
        else:
            note = (
                f"Nothing from the catalogue airs in the next {days} days, and AniList has no "
                "future episode scheduled for any title in it."
            )
    if stale:
        note = ("AniList could not be reached just now, so this is the last schedule we had. " + (note or "")).strip()

    return {
        "generated_at": int(now.timestamp()),
        "timezone": "Asia/Kolkata",
        "window_label": f"{_day_label(window_start)} – {_day_label(window_end - timedelta(days=1))}",
        "window_start": int(window_start.timestamp()),
        "window_end": int(window_end.timestamp()),
        "days": days_out,
        "next_up": upcoming[:NEXT_UP],
        "airing": airing,
        "finished": finished,
        "undated": undated,
        "totals": {
            "titles": len(rows),
            "episodes_this_week": week_count,
            "airing": len(airing),
            "finished": len(finished),
            "undated": len(undated),
        },
        "stale": stale,
        "note": note,
    }


async def calendar(session: AsyncSession, days: int = 7) -> dict:
    """The airing calendar for the whole catalogue."""
    days = max(1, min(days, 30))
    rows = (
        await session.execute(
            select(Title).where(Title.source == "anilist").order_by(Title.title)
        )
    ).scalars().all()
    ids = [int(title.source_id) for title in rows if str(title.source_id).isdigit()]
    schedule, stale = await _schedule(session, ids)
    return _shape(rows, schedule, datetime.now(timezone.utc), days, stale)


def debug_payload(payload: dict) -> str:
    """One line for the logs: what the page will say, without the episodes."""
    return json.dumps(payload.get("totals") or {})
