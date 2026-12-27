"""Leads from the landing page: one public write, one guarded read.

The write is deliberately boring. A visitor must never see an error, so every
outcome - stored, rate limited, missing a name, database down - answers the same
short `{"ok": true}` and only the server log knows the difference. The read is a
bearer token that lives in the service environment; with no token configured the
endpoint stays shut rather than falling open.
"""
from __future__ import annotations

import hmac

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..db import get_session
from ..models import Lead
from ..ratelimit import TokenBucket

router = APIRouter(tags=["leads"])

# The landing page lives on another origin, so the write answers its own CORS
# preflight instead of relying on the app-wide allowlist (which stays narrow
# because it carries credentials).
LEAD_CORS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Max-Age": "86400",
}

# A handful a minute per address is plenty for a form a human fills in.
lead_limiter = TokenBucket(settings.leads_per_minute)

OK = {"ok": True}


def client_ip(request: Request) -> str:
    """The caller's address, behind Render's proxy."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.options("/leads")
async def leads_preflight() -> Response:
    return Response(status_code=204, headers=LEAD_CORS)


@router.post("/leads")
async def create_lead(payload: dict, request: Request, session: AsyncSession = Depends(get_session)):
    """Store one enquiry. Always answers ok, whatever happens underneath."""
    try:
        if not await lead_limiter.take(client_ip(request)):
            print("[leads] rate limited", flush=True)
            return JSONResponse(OK, headers=LEAD_CORS)

        def field(name: str, limit: int) -> str:
            value = payload.get(name)
            return str(value).strip()[:limit] if value is not None else ""

        lead = Lead(
            name=field("name", 120),
            business=field("business", 160) or None,
            phone=field("phone", 40) or None,
            niche=field("niche", 80) or None,
            demo=field("demo", 300) or None,
            page=field("page", 300) or None,
            ts=field("ts", 40) or None,
            ip=client_ip(request)[:64],
        )
        # A name and one way to reach them; anything else is optional.
        if not lead.name or not lead.phone:
            print(f"[leads] rejected an incomplete lead: name={bool(lead.name)} phone={bool(lead.phone)}", flush=True)
            return JSONResponse(OK, headers=LEAD_CORS)

        session.add(lead)
        await session.commit()
        print(f"[leads] stored lead {lead.id} from {lead.ip}", flush=True)
    except Exception as exc:  # never surface a failure to the visitor
        print(f"[leads] store failed: {type(exc).__name__}: {exc}", flush=True)
        try:
            await session.rollback()
        except Exception:
            pass
    return JSONResponse(OK, headers=LEAD_CORS)


@router.get("/leads")
async def list_leads(
    authorization: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
):
    """The newest 50 leads, for him only."""
    expected = settings.leads_token.strip()
    if not expected:
        raise HTTPException(status_code=503, detail="lead reads are not configured")
    supplied = (authorization or "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="unauthorized")

    rows = (
        await session.execute(select(Lead).order_by(Lead.created_at.desc()).limit(50))
    ).scalars().all()
    return {
        "count": len(rows),
        "leads": [
            {
                "id": row.id,
                "name": row.name,
                "business": row.business,
                "phone": row.phone,
                "niche": row.niche,
                "demo": row.demo,
                "page": row.page,
                "ts": row.ts,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in rows
        ],
    }
