"""Ask Kitsune: the HTTP layer.

All the thinking lives in `app/assistant.py`; this file only checks the request,
applies the per-browser rate limit and returns the answer. Keeping the two apart
means the flow can be tested without HTTP.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from .. import assistant
from ..config import settings
from ..db import get_session
from ..ratelimit import TokenBucket
from ..schemas import AskIn, AskOut

router = APIRouter(prefix="/api/assistant", tags=["assistant"])

# One bucket per browser session, not per user: the assistant works signed out.
# Cached answers are served before this is charged, so repeats stay free.
ask_limiter = TokenBucket(settings.assistant_per_minute)


@router.post("/ask", response_model=AskOut)
async def ask_endpoint(payload: AskIn, session: AsyncSession = Depends(get_session)):
    if not await ask_limiter.take(payload.session_id):
        raise HTTPException(
            status_code=429,
            detail="Give it a few seconds - the assistant answers a handful of questions a minute.",
            headers={"Retry-After": "20"},
        )
    return await assistant.ask(session, payload.query)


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
    return {
        "configured": bool(entries),
        "primary": entries[0] if entries else None,
        "providers": entries,
        "remaining": sum(entry["remaining"] for entry in entries),
        "cache_days": settings.assistant_cache_days,
    }
