"""Community writes: ratings, comments, watchlist, watch progress.

This module is where the concurrency work lives. Read the comments in
`upsert_rating` and `put_progress` first: those two are the interview answers.

Transaction note: the request's session is already inside a transaction by the
time we get here (the auth dependency read the user), so every handler works in
that transaction and commits once at the end. Nothing opens a nested one.
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from sqlalchemy import delete, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..db import get_session
from ..models import (
    ActivityEvent,
    Comment,
    IdempotencyKey,
    Rating,
    Title,
    User,
    WatchlistItem,
    WatchProgress,
)
from ..ratelimit import TokenBucket
from ..realtime import manager
from ..schemas import (
    CommentIn,
    CommentOut,
    HistoryIn,
    HistoryOut,
    ProgressIn,
    ProgressOut,
    RatingIn,
    RatingOut,
    UserOut,
    WatchlistIn,
    WatchlistOut,
)
from ..security import current_user

router = APIRouter(prefix="/api/community", tags=["community"])


comment_limiter = TokenBucket(max(20, settings.rate_limit_per_minute // 3))


def _record_activity(session: AsyncSession, user_id: uuid.UUID, title_id: int, kind: str, payload: dict) -> None:
    session.add(ActivityEvent(user_id=user_id, title_id=title_id, kind=kind, payload=payload))


@router.get("/activity")
async def recent_activity(session: AsyncSession = Depends(get_session)):
    rows = await session.execute(select(ActivityEvent).order_by(ActivityEvent.id.desc()).limit(12))
    out = []
    for ev in rows.scalars():
        user = await session.get(User, ev.user_id) if ev.user_id else None
        title = await session.get(Title, ev.title_id) if ev.title_id else None
        out.append(
            {
                "id": ev.id,
                "kind": ev.kind,
                "payload": ev.payload,
                "created_at": ev.created_at.isoformat(),
                "user": UserOut.model_validate(user).model_dump(mode="json") if user else None,
                "title": {"id": title.id, "slug": title.slug, "title": title.title} if title else None,
            }
        )
    return out


@router.post("/titles/{title_id}/rating", response_model=RatingOut)
async def upsert_rating(
    title_id: int,
    payload: RatingIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
):
    """Rate a title, keeping the aggregate exact under concurrency.

    The trap: two requests from the same person arriving together would each read
    the old score, each compute "new minus old", and the second delta would land
    on a sum that already included the first one. The average drifts.

    The fix is a pessimistic lock on the one row that can conflict
    (`SELECT ... FOR UPDATE` on the person's rating), so the two requests queue
    inside Postgres instead of both deciding from the same stale read. The
    aggregate is then a single UPDATE that adds a delta, which Postgres applies
    atomically - there is no read-modify-write on title_stats anywhere.
    """
    title = await session.get(Title, title_id)
    if title is None:
        raise HTTPException(404, "Title not found")

    # 1. Lock (or discover the absence of) this person's rating row.
    previous = (
        await session.execute(
            select(Rating.score)
            .where(Rating.user_id == user.id, Rating.title_id == title_id)
            .with_for_update()
        )
    ).scalar_one_or_none()

    if previous is None:
        # 2a. First rating. ON CONFLICT DO NOTHING makes two simultaneous
        #     first-ratings safe: one inserts, the other falls through to 2b.
        inserted = (
            await session.execute(
                pg_insert(Rating)
                .values(user_id=user.id, title_id=title_id, score=payload.score)
                .on_conflict_do_nothing(index_elements=["user_id", "title_id"])
                .returning(Rating.score)
            )
        ).scalar_one_or_none()
        if inserted is not None:
            delta_count, delta_sum = 1, payload.score
        else:
            previous = (
                await session.execute(
                    select(Rating.score)
                    .where(Rating.user_id == user.id, Rating.title_id == title_id)
                    .with_for_update()
                )
            ).scalar_one()
            delta_count, delta_sum = 0, payload.score - previous
            await session.execute(
                update(Rating)
                .where(Rating.user_id == user.id, Rating.title_id == title_id)
                .values(score=payload.score)
            )
    else:
        delta_count, delta_sum = 0, payload.score - previous
        await session.execute(
            update(Rating).where(Rating.user_id == user.id, Rating.title_id == title_id).values(score=payload.score)
        )

    # 3. One statement, one row, delta arithmetic. `rating_sum` inside SET is the
    #    pre-update value, so the new average is computed from the new sum.
    row = (
        await session.execute(
            text(
                """
                INSERT INTO title_stats (title_id, rating_count, rating_sum, rating_avg)
                VALUES (:t, :dc, :ds,
                        COALESCE(ROUND(CAST(CAST(:ds AS integer) AS numeric)
                                       / NULLIF(CAST(:dc AS integer), 0), 2), 0))
                ON CONFLICT (title_id) DO UPDATE SET
                    rating_count = title_stats.rating_count + CAST(:dc AS integer),
                    rating_sum   = title_stats.rating_sum + CAST(:ds AS integer),
                    rating_avg   = ROUND(CAST(title_stats.rating_sum + CAST(:ds AS integer) AS numeric)
                                         / NULLIF(title_stats.rating_count + CAST(:dc AS integer), 0), 2),
                    updated_at   = now()
                RETURNING rating_count, rating_sum, rating_avg
                """
            ),
            {"t": title_id, "dc": delta_count, "ds": delta_sum},
        )
    ).one()

    _record_activity(session, user.id, title_id, "rating", {"score": payload.score})
    await session.commit()

    avg, count = float(row.rating_avg or 0), int(row.rating_count)
    manager.broadcast(
        f"title:{title_id}",
        {
            "type": "rating.updated",
            "title_id": title_id,
            "rating_avg": avg,
            "rating_count": count,
            "actor": {"display_name": user.display_name, "username": user.username, "accent": user.accent},
        },
    )
    manager.broadcast(
        "lobby",
        {
            "type": "activity",
            "kind": "rating",
            "text": f"{user.display_name} rated {title.title} {payload.score}/10",
            "slug": title.slug,
            "title": title.title,
            "accent": user.accent,
        },
    )
    return RatingOut(rating_avg=avg, rating_count=count, my_rating=payload.score)


@router.delete("/titles/{title_id}/rating", status_code=204)
async def remove_rating(
    title_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
):
    previous = (
        await session.execute(
            select(Rating.score).where(Rating.user_id == user.id, Rating.title_id == title_id).with_for_update()
        )
    ).scalar_one_or_none()
    if previous is None:
        return Response(status_code=204)

    await session.execute(delete(Rating).where(Rating.user_id == user.id, Rating.title_id == title_id))
    row = (
        await session.execute(
            text(
                """
                UPDATE title_stats SET
                    rating_count = GREATEST(rating_count - 1, 0),
                    rating_sum   = GREATEST(rating_sum - CAST(:ds AS integer), 0),
                    rating_avg   = ROUND(CAST(GREATEST(rating_sum - CAST(:ds AS integer), 0) AS numeric)
                                         / NULLIF(GREATEST(rating_count - 1, 0), 0), 2),
                    updated_at   = now()
                WHERE title_id = :t
                RETURNING rating_count, rating_avg
                """
            ),
            {"t": title_id, "ds": previous},
        )
    ).one()
    await session.commit()

    manager.broadcast(
        f"title:{title_id}",
        {
            "type": "rating.updated",
            "title_id": title_id,
            "rating_avg": float(row.rating_avg or 0),
            "rating_count": int(row.rating_count),
        },
    )
    return Response(status_code=204)


@router.post("/titles/{title_id}/comments", response_model=CommentOut, status_code=201)
async def add_comment(
    title_id: int,
    payload: CommentIn,
    response: Response,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
):
    if not await comment_limiter.take(str(user.id)):
        response.headers["Retry-After"] = "20"
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Slow down a moment - too many comments")

    body = payload.body.strip()
    if not body:
        raise HTTPException(422, "Comment is empty")

    title = await session.get(Title, title_id)
    if title is None:
        raise HTTPException(404, "Title not found")

    comment = Comment(title_id=title_id, user_id=user.id, body=body)
    session.add(comment)
    await session.flush()
    await session.execute(
        text(
            """
            INSERT INTO title_stats (title_id, comment_count) VALUES (:t, 1)
            ON CONFLICT (title_id) DO UPDATE SET
                comment_count = title_stats.comment_count + 1, updated_at = now()
            """
        ),
        {"t": title_id},
    )
    _record_activity(session, user.id, title_id, "comment", {"excerpt": body[:80]})
    await session.commit()

    out = CommentOut(
        id=comment.id,
        body=comment.body,
        created_at=comment.created_at,
        user=UserOut.model_validate(user),
    )
    manager.broadcast(
        f"title:{title_id}",
        {"type": "comment.created", "title_id": title_id, "comment": out.model_dump(mode="json")},
    )
    manager.broadcast(
        "lobby",
        {
            "type": "activity",
            "kind": "comment",
            "text": f"{user.display_name} commented on {title.title}",
            "slug": title.slug,
            "title": title.title,
            "accent": user.accent,
        },
    )
    return out


@router.get("/titles/{title_id}/comments", response_model=list[CommentOut])
async def list_comments(
    title_id: int,
    before_id: int | None = None,
    limit: int = 40,
    session: AsyncSession = Depends(get_session),
):
    stmt = select(Comment).where(Comment.title_id == title_id)
    if before_id:
        stmt = stmt.where(Comment.id < before_id)
    rows = await session.execute(stmt.order_by(Comment.id.desc()).limit(min(limit, 100)))
    return [
        CommentOut(id=c.id, body=c.body, created_at=c.created_at, user=UserOut.model_validate(c.user))
        for c in rows.scalars()
    ]


@router.post("/watchlist", response_model=WatchlistOut)
async def mutate_watchlist(
    payload: WatchlistIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    """Add or remove a title, safely replayable.

    A double-click or a mobile retry sends the same request twice. With an
    Idempotency-Key the first attempt is recorded and the duplicate gets its
    stored response back, so the client sees one answer and the table gets one
    write.
    """
    endpoint = "watchlist"
    key = f"{user.id}:{endpoint}:{idempotency_key}" if idempotency_key else None

    if key:
        claimed = (
            await session.execute(
                pg_insert(IdempotencyKey)
                .values(key=key, user_id=user.id, endpoint=endpoint, state="in_flight")
                .on_conflict_do_nothing(index_elements=["key"])
                .returning(IdempotencyKey.key)
            )
        ).scalar_one_or_none()
        await session.commit()

        if claimed is None:
            for _ in range(40):  # up to ~2s for the original request to finish
                stored = (await session.execute(select(IdempotencyKey).where(IdempotencyKey.key == key))).scalar_one()
                state, body = stored.state, stored.body
                await session.commit()
                if state == "done" and body:
                    return WatchlistOut(**body, replayed=True)
                await asyncio.sleep(0.05)
            raise HTTPException(status.HTTP_409_CONFLICT, "Duplicate request still in flight")

    title = await session.get(Title, payload.title_id)
    if title is None:
        raise HTTPException(404, "Title not found")

    existing = (
        await session.execute(
            select(WatchlistItem.title_id).where(
                WatchlistItem.user_id == user.id, WatchlistItem.title_id == payload.title_id
            )
        )
    ).scalar_one_or_none() is not None

    want = {"add": True, "remove": False}.get(payload.action, not existing)
    if want and not existing:
        await session.execute(
            pg_insert(WatchlistItem)
            .values(user_id=user.id, title_id=payload.title_id)
            .on_conflict_do_nothing(index_elements=["user_id", "title_id"])
        )
        _record_activity(session, user.id, payload.title_id, "watchlist", {"action": "add"})
    elif not want and existing:
        await session.execute(
            delete(WatchlistItem).where(
                WatchlistItem.user_id == user.id, WatchlistItem.title_id == payload.title_id
            )
        )

    if key:
        await session.execute(
            update(IdempotencyKey)
            .where(IdempotencyKey.key == key)
            .values(state="done", status_code=200, body={"title_id": payload.title_id, "in_watchlist": want})
        )
    await session.commit()

    manager.broadcast(
        f"title:{payload.title_id}",
        {"type": "watchlist.updated", "title_id": payload.title_id, "in_watchlist": want},
    )
    if want:
        manager.broadcast(
            "lobby",
            {
                "type": "activity",
                "kind": "watchlist",
                "text": f"{user.display_name} added {title.title} to their list",
                "slug": title.slug,
                "title": title.title,
                "accent": user.accent,
            },
        )
    return WatchlistOut(title_id=payload.title_id, in_watchlist=want)


@router.get("/watchlist")
async def my_watchlist(session: AsyncSession = Depends(get_session), user: User = Depends(current_user)):
    rows = await session.execute(
        select(Title)
        .join(WatchlistItem, WatchlistItem.title_id == Title.id)
        .where(WatchlistItem.user_id == user.id)
        .order_by(WatchlistItem.created_at.desc())
    )
    return [
        {
            "id": t.id,
            "slug": t.slug,
            "title": t.title,
            "poster": f"/media/{t.poster}" if t.poster else None,
            "year": t.year,
            "episodes": t.episodes,
            "genres": t.genres,
        }
        for t in rows.scalars()
    ]


@router.put("/progress/{title_id}", response_model=ProgressOut)
async def put_progress(
    title_id: int,
    payload: ProgressIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
):
    """Optimistic locking on the resume point.

    Two tabs (or a phone and a laptop) both playing the same show will push
    progress. Last-write-wins silently rewinds one of them. The client sends the
    `updated_at` it last saw; the write only lands if the row still has that
    value. If it doesn't, the server answers 409 with the current state and the
    client decides what to do (here: the UI offers to jump to the other device's
    position).
    """
    current = (
        await session.execute(
            select(WatchProgress)
            .where(WatchProgress.user_id == user.id, WatchProgress.title_id == title_id)
            .with_for_update()
        )
    ).scalar_one_or_none()

    if current is not None and payload.expected_updated_at is not None:
        if current.updated_at != payload.expected_updated_at:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                detail={
                    "message": "Progress changed on another device",
                    "current": {
                        "episode": current.episode,
                        "position_seconds": current.position_seconds,
                        "updated_at": current.updated_at.isoformat(),
                    },
                },
            )

    if current is None:
        current = WatchProgress(
            user_id=user.id,
            title_id=title_id,
            episode=payload.episode,
            position_seconds=payload.position_seconds,
            duration_seconds=payload.duration_seconds,
        )
        session.add(current)
    else:
        current.episode = payload.episode
        current.position_seconds = payload.position_seconds
        current.duration_seconds = payload.duration_seconds
    await session.flush()
    # updated_at is filled in by Postgres (onupdate=now()), so read it back while
    # we are still in async context instead of touching it after commit.
    await session.refresh(current)
    await session.commit()

    percent = round(100.0 * current.position_seconds / max(current.duration_seconds, 1), 1)
    return ProgressOut(
        episode=current.episode,
        position_seconds=current.position_seconds,
        duration_seconds=current.duration_seconds,
        updated_at=current.updated_at,
        percent=percent,
    )

# --- watch history ---------------------------------------------------------
#
# A history entry is a WatchProgress row: one row per member and title, with
# `updated_at` as the moment it was last opened. Reusing the table means the
# home page's Continue watching rail and the /history page can never disagree
# about what was watched, and there is one place where a position is written.
#
# The write is deliberately last-write-wins, unlike put_progress above: opening
# a title from a second device is not a conflict, it is just a newer look. The
# optimistic lock stays on the endpoint that moves the resume point.


def _percent(position: int, duration: int) -> float | None:
    if not position or not duration:
        return None
    return round(min(100.0, 100.0 * position / max(duration, 1)), 1)


@router.post("/history/{title_id}")
async def record_history(
    title_id: int,
    payload: HistoryIn | None = None,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
):
    """Record that this member opened or played a title.

    Called once when a title page opens and again when the trailer starts, so
    the rail follows what someone actually reached for rather than what the
    catalogue would like them to see.
    """
    body = payload or HistoryIn()
    title = (await session.execute(select(Title).where(Title.id == title_id))).scalar_one_or_none()
    if title is None:
        raise HTTPException(404, "Title not found")

    row = (
        await session.execute(
            select(WatchProgress).where(
                WatchProgress.user_id == user.id, WatchProgress.title_id == title_id
            )
        )
    ).scalar_one_or_none()

    duration = body.duration_seconds or (title.duration or 24) * 60
    if row is None:
        row = WatchProgress(
            user_id=user.id,
            title_id=title_id,
            episode=body.episode,
            position_seconds=body.position_seconds,
            duration_seconds=duration,
        )
        session.add(row)
    else:
        row.episode = body.episode
        if body.position_seconds:
            row.position_seconds = body.position_seconds
        if body.duration_seconds:
            row.duration_seconds = body.duration_seconds
        # `onupdate` only fires when a column actually changes, and re-opening
        # the same title changes nothing but the time. Set it out loud.
        row.updated_at = datetime.now(timezone.utc)

    await session.commit()
    await session.refresh(row)
    return {
        "title_id": title_id,
        "slug": title.slug,
        "last_opened": row.updated_at,
        "position_percent": _percent(row.position_seconds, row.duration_seconds),
    }


@router.get("/history", response_model=HistoryOut)
async def my_history(
    limit: int = 60,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
):
    """Everything this member has opened, newest first, plus the rail it implies.

    The "because" row is built from the most recent entry's genres and leaves out
    anything already in the history, so the shelf never repeats what is above it.
    """
    from .catalog import _stats_map, card

    rows = (
        await session.execute(
            select(Title, WatchProgress)
            .join(WatchProgress, WatchProgress.title_id == Title.id)
            .where(WatchProgress.user_id == user.id)
            .order_by(WatchProgress.updated_at.desc())
            .limit(max(1, min(limit, 200)))
        )
    ).all()

    titles = [title for title, _ in rows]
    stats = await _stats_map(session, [title.id for title in titles])
    watchlist = set(
        (
            await session.execute(
                select(WatchlistItem.title_id).where(WatchlistItem.user_id == user.id)
            )
        ).scalars()
    )

    items = [
        card(
            title,
            stats.get(title.id),
            in_watchlist=title.id in watchlist,
            progress=_percent(progress.position_seconds, progress.duration_seconds),
        ).model_copy(update={"last_opened": progress.updated_at})
        for title, progress in rows
    ]

    because = None
    if titles:
        seed = titles[0]
        seen = {title.id for title in titles}
        similar = list(
            (
                await session.execute(
                    select(Title)
                    .where(
                        Title.id != seed.id,
                        Title.id.notin_(seen),
                        Title.genres.overlap(seed.genres or []),
                    )
                    .order_by(Title.popularity.desc().nullslast())
                    .limit(12)
                )
            ).scalars()
        )
        if similar:
            similar_stats = await _stats_map(session, [title.id for title in similar])
            because = {
                "key": "because",
                "title": f"Because you watched {seed.title}",
                "subtitle": "Same genres, a different story",
                "kind": "poster",
                "items": [
                    card(title, similar_stats.get(title.id), in_watchlist=title.id in watchlist).model_dump()
                    for title in similar
                ],
            }

    return HistoryOut(items=items, because=because)


@router.delete("/history/{title_id}", status_code=204)
async def forget_history(
    title_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
):
    """Drop one title from the history. The position goes with it: this is the
    "forget I watched that" button, not a pause."""
    await session.execute(
        delete(WatchProgress).where(
            WatchProgress.user_id == user.id, WatchProgress.title_id == title_id
        )
    )
    await session.commit()
    return Response(status_code=204)
