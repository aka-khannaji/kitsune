"""Seed the database from data/seed.json.

Run:  python -m app.seed            (drops and rebuilds the demo data)
      python -m app.seed --keep     (leaves existing rows alone)

The JSON is produced either by tools/fetch_seed.py (AniList + JustWatch, no key
needed - what the demo ships with) or by app/importers/tmdb.py (TMDB, needs
TMDB_API_KEY). Both write the same shape, so this script does not care which.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import random
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import delete, select, text

from .db import Base, SessionLocal, engine
from .models import (
    ActivityEvent,
    Comment,
    Rating,
    Title,
    TitleCharacter,
    TitleStats,
    User,
    WatchOffer,
    WatchProgress,
    WatchlistItem,
)
from .security import hash_password

DATA = Path(__file__).resolve().parent.parent.parent / "data" / "seed.json"

DEMO_PASSWORD = "kitsune123"
DEMO_USERS = [
    ("aarav", "Aarav Mehta", "aarav@kitsune.dev", "#ff3d5a"),
    ("meera", "Meera Iyer", "meera@kitsune.dev", "#4ad9c4"),
    ("rohan", "Rohan Das", "rohan@kitsune.dev", "#ff8a3d"),
    ("ishaan", "Ishaan Verma", "ishaan@kitsune.dev", "#8b7dff"),
    ("tanvi", "Tanvi Rao", "tanvi@kitsune.dev", "#ffd166"),
    ("kabir", "Kabir Sheikh", "kabir@kitsune.dev", "#ff6fb5"),
]

COMMENTS = [
    "The direction in the last two episodes is unreal. Studio really cooked here.",
    "Watched the whole first cour in one sitting. No regrets.",
    "Episode {ep} is the one that sold me on this. The pacing finally clicks.",
    "Sound design carries so much of this. Headphones recommended.",
    "Rewatching with a friend who has never seen it - still holds up completely.",
    "The {genre} angle is doing a lot of work here and I am here for it.",
    "Slow start, but everything after episode 3 pays it off.",
    "Not perfect, but the character writing is doing more than most shows this season.",
    "Anyone else catch the foreshadowing in the OP?",
    "This is the show I keep recommending to people who say they are bored of anime.",
    "The animation budget clearly went into episode {ep}. Worth it.",
    "Second watch hits differently once you know how it ends.",
]

ACTIVITY_TEXT = [
    ("rating", "rated {title} {score}/10"),
    ("comment", "commented on {title}"),
    ("watchlist", "added {title} to their list"),
]


# AniList appends lines like "(Source: Crunchyroll)" or "(Source: Manga)" to some
# descriptions. They are attribution noise inside a synopsis, so drop them on the
# way in - the app credits AniList and JustWatch in the footer instead.
SOURCE_LINE = re.compile(r"^\s*\(?\s*sources?\s*:\s*[^)\n]*\)?\s*$", re.IGNORECASE | re.MULTILINE)


def clean_synopsis(text: str | None) -> str:
    if not text:
        return ""
    cleaned = SOURCE_LINE.sub("", text)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def best_offers(raw_offers: list[dict]) -> list[dict]:
    """JustWatch returns one row per quality tier; keep one per provider+type."""
    rank = {"4K": 3, "HD": 2, "SD": 1}
    best: dict[tuple[str, str], dict] = {}
    for offer in raw_offers:
        key = (offer.get("provider_key") or offer.get("provider") or "?", offer.get("monetization") or "FLATRATE")
        current = best.get(key)
        if current is None or rank.get(offer.get("presentation") or "", 0) > rank.get(current.get("presentation") or "", 0):
            best[key] = offer
    return list(best.values())


def parse_price(raw) -> float | None:
    """JustWatch sends prices as display strings ('₹399.00', '$3.99')."""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    digits = "".join(ch for ch in str(raw) if ch.isdigit() or ch == ".")
    try:
        return float(digits) if digits else None
    except ValueError:
        return None


def icon_url(template: str | None) -> str | None:
    if not template:
        return None
    return (
        "https://images.justwatch.com"
        + template.replace("{profile}", "s100").replace("{format}", "png")
    )


async def seed(keep: bool = False) -> None:
    payload = json.loads(DATA.read_text())
    async with engine.begin() as conn:
        if not keep:
            await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    rng = random.Random(7)
    now = datetime.now(timezone.utc)

    async with SessionLocal() as session:
        existing = (await session.execute(select(Title.id))).scalars().all()
        if keep and existing:
            print(f"{len(existing)} titles already present, leaving them alone")
            return

        # --- accounts -------------------------------------------------------
        users: list[User] = []
        for username, display_name, email, accent in DEMO_USERS:
            user = User(
                username=username,
                display_name=display_name,
                email=email,
                password_hash=hash_password(DEMO_PASSWORD),
                accent=accent,
            )
            session.add(user)
            users.append(user)
        await session.flush()

        # --- catalogue ------------------------------------------------------
        titles: list[Title] = []
        for item in payload:
            title = Title(
                source=item.get("source", "anilist"),
                source_id=str(item["source_id"]),
                slug=item["slug"],
                title=item["title"],
                title_romaji=item.get("title_romaji"),
                title_native=item.get("title_native"),
                synopsis=clean_synopsis(item.get("synopsis")),
                poster=item.get("poster"),
                banner=item.get("banner"),
                accent=item.get("accent"),
                genres=item.get("genres") or [],
                studios=item.get("studios") or [],
                score=item.get("score"),
                episodes=item.get("episodes"),
                duration=item.get("duration"),
                status=item.get("status"),
                format=item.get("format"),
                season=item.get("season"),
                year=item.get("year"),
                popularity=item.get("popularity"),
                trailer=item.get("trailer"),
                buckets=item.get("buckets") or [],
            )
            session.add(title)
            titles.append(title)
        await session.flush()

        for title, item in zip(titles, payload):
            for character in item.get("characters") or []:
                session.add(
                    TitleCharacter(
                        title_id=title.id,
                        name=character["name"],
                        image=character.get("image"),
                        role=character.get("role"),
                        voice_actor=character.get("voice_actor"),
                    )
                )
            for offer in best_offers(item.get("offers") or []):
                session.add(
                    WatchOffer(
                        title_id=title.id,
                        region=item.get("region", "IN"),
                        provider=offer.get("provider") or "Unknown",
                        provider_key=offer.get("provider_key") or "unknown",
                        icon=icon_url(offer.get("icon")),
                        monetization=offer.get("monetization") or "FLATRATE",
                        presentation=offer.get("presentation"),
                        url=offer.get("url"),
                        price=parse_price(offer.get("price")),
                        currency=offer.get("currency"),
                    )
                )
        await session.flush()

        # --- community history, so the app does not look empty --------------
        stats: dict[int, TitleStats] = {}
        for title in titles:
            stats[title.id] = TitleStats(title_id=title.id, rating_count=0, rating_sum=0, rating_avg=0, comment_count=0, watchers=0)
            session.add(stats[title.id])

        comments_added = 0
        for title in titles:
            base = title.popularity or 5000
            raters = rng.sample(users, k=min(len(users), 1 + int(base > 60000) + int(base > 120000)))
            for user in raters:
                score = rng.choice([7, 8, 8, 9, 9, 10])
                session.add(Rating(user_id=user.id, title_id=title.id, score=score))
                s = stats[title.id]
                s.rating_count += 1
                s.rating_sum += score
                s.rating_avg = round(s.rating_sum / s.rating_count, 2)

            if base > 40000:
                # sample bodies without replacement so one title never shows the
                # same sentence twice from two different people
                bodies = rng.sample(COMMENTS, k=min(3, len(COMMENTS)))
                for index, user in enumerate(rng.sample(users, k=rng.randint(1, 3))):
                    body = bodies[index].format(ep=rng.randint(3, 12), genre=(title.genres or ["drama"])[0].lower())
                    session.add(
                        Comment(
                            title_id=title.id,
                            user_id=user.id,
                            body=body,
                            created_at=now - timedelta(hours=rng.randint(1, 70), minutes=rng.randint(0, 59)),
                        )
                    )
                    stats[title.id].comment_count += 1
                    comments_added += 1

        aarav = users[0]
        for title in titles[:6]:
            session.add(WatchlistItem(user_id=aarav.id, title_id=title.id))
        for title, pos in zip(titles[8:12], [420, 900, 180, 1320]):
            session.add(
                WatchProgress(
                    user_id=aarav.id,
                    title_id=title.id,
                    episode=rng.randint(2, 9),
                    position_seconds=pos,
                    duration_seconds=1440,
                )
            )

        for i in range(14):
            user = rng.choice(users)
            title = rng.choice(titles)
            kind, template = rng.choice(ACTIVITY_TEXT)
            payload_text = template.format(title=title.title, score=rng.randint(6, 10))
            session.add(
                ActivityEvent(
                    user_id=user.id,
                    title_id=title.id,
                    kind=kind,
                    payload={"text": f"{user.display_name} {payload_text}"},
                    created_at=now - timedelta(minutes=i * 7),
                )
            )

        await session.commit()

        # Ask's hybrid search needs one vector per title, and a fresh seed leaves
        # the column empty - the one-off backfill script was the only thing that
        # ever filled it, so a seeded catalogue answered lexical-only. Best
        # effort: no key, or a provider that refuses, must not fail a seed.
        try:
            from . import vector_store

            embedded = await vector_store.sync_index(session)
            if embedded:
                print(f"vectors: embedded {embedded} titles", flush=True)
        except Exception as exc:  # noqa: BLE001 - the catalogue is still usable
            print(f"vectors: skipped ({type(exc).__name__}: {exc})", flush=True)

    print(f"seeded {len(titles)} titles, {comments_added} comments, {len(users)} demo accounts (password: {DEMO_PASSWORD})")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--keep", action="store_true", help="do not drop existing tables")
    args = parser.parse_args()
    asyncio.run(seed(keep=args.keep))


if __name__ == "__main__":
    main()
