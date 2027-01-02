"""Ask Kitsune: the HTTP layer.

All the thinking lives in `app/assistant.py`; this file only checks the request,
applies the per-browser rate limit and returns the answer. Keeping the two apart
means the flow can be tested without HTTP.
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from .. import assistant
from ..config import settings
from ..db import get_session
from ..models import User
from ..security import optional_user
import time

from ..ratelimit import TokenBucket
from ..schemas import AskIn, AskOut

router = APIRouter(prefix="/api/assistant", tags=["assistant"])

# One bucket per browser session, not per user: the assistant works signed out.
# Cached answers are served before this is charged, so repeats stay free.
ask_limiter = TokenBucket(settings.assistant_per_minute)


@router.post("/stream")
async def stream_endpoint(
    payload: AskIn,
    personalize: bool = Query(True, description="set to false only to compare against a non-personalised answer"),
    debug: bool = Query(False, description="add the failure's type to the error event; for the server's own checks"),
    session: AsyncSession = Depends(get_session),
    user: User | None = Depends(optional_user),
):
    """Same question, streamed back as Server-Sent Events.

    Each event is one JSON object on a `data:` line:
      start  - what the question was understood as, and which providers will be tried
      delta  - a piece of the intro sentence, rendered as it arrives
      done   - the finished answer, already validated against the catalogue

    The rate limit is charged here too, before any provider is touched.
    """
    if not await ask_limiter.take(payload.session_id):
        raise HTTPException(
            status_code=429,
            detail="Give it a few seconds - the assistant answers a handful of questions a minute.",
            headers={"Retry-After": "20"},
        )

    async def events():
        try:
            async for event in assistant.ask_stream(session, payload.query, user if personalize else None):
                yield f"data: {json.dumps(event)}\n\n"
            return
        except Exception as exc:  # never leave the stream hanging
            print(f"[ask] stream failed: {type(exc).__name__}: {exc}", flush=True)
            failure = exc

        # The stream is the nicer path, not the only one. The plain endpoint
        # answers the same question from the same catalogue, so a stream that
        # dies still gets a person a real answer instead of an error panel.
        try:
            # A failed statement can leave the session's transaction aborted;
            # the plain path would fail on the same poisoned session.
            await session.rollback()
            answer = await assistant.ask(session, payload.query, user if personalize else None)
            yield f"data: {json.dumps({'type': 'done', 'answer': answer})}\n\n"
            return
        except Exception as second:  # nothing left to try
            print(f"[ask] plain fallback failed: {type(second).__name__}: {second}", flush=True)

        message = "The assistant could not answer just now."
        if debug:
            message = f"{message} [{type(failure).__name__}: {failure}]"
        yield f"data: {json.dumps({'type': 'error', 'message': message})}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/ask", response_model=AskOut)
async def ask_endpoint(
    payload: AskIn,
    personalize: bool = Query(True),
    session: AsyncSession = Depends(get_session),
    user: User | None = Depends(optional_user),
):
    if not await ask_limiter.take(payload.session_id):
        raise HTTPException(
            status_code=429,
            detail="Give it a few seconds - the assistant answers a handful of questions a minute.",
            headers={"Retry-After": "20"},
        )
    return await assistant.ask(session, payload.query, user if personalize else None)


@router.get("/status")
async def status(session: AsyncSession = Depends(get_session)):
    """What the page shows under the box: which model, and how much of the free
    daily allowance is left. Public on purpose - it holds no secrets."""
    entries = []
    for provider in assistant.provider_chain():
        used = await assistant.model_calls_today(session, provider.name)
        entries.append(
            {
                "provider": provider.name,
                "model": provider.model,
                "daily_limit": provider.daily_limit,
                "used_today": used,
                "remaining": max(0, provider.daily_limit - used),
            }
        )
    for entry in entries:
        entry.update(assistant.PROVIDER_STATE.get(entry["provider"], {}))
        entry.setdefault("successes", 0)
        entry.setdefault("failures", 0)
        entry.setdefault("last_error", None)
        entry.setdefault("consecutive_failures", 0)
        entry["in_chain"] = True
        left = int(float(entry.get("cooldown_until") or 0) - time.time())
        entry["cooling_down"] = left > 0
        entry["cooldown_seconds_left"] = max(0, left)
        entry.pop("cooldown_until", None)
        entry["streaming_timeout_seconds"] = None

    return {
        "configured": bool(entries),
        "primary": entries[0] if entries else None,
        "providers": entries,
        "remaining": sum(entry["remaining"] for entry in entries),
        "cache_days": settings.assistant_cache_days,
        "first_token_ms": settings.assistant_first_token_ms,
    }
