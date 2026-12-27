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
from fastapi.responses import HTMLResponse, JSONResponse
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


LEADS_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="robots" content="noindex" />
<title>Leads</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body { margin: 0; background: #0a0a0f; color: #f2efe9;
         font: 16px/1.5 ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
  main { max-width: 760px; margin: 0 auto; padding: 28px 18px 60px; }
  h1 { font-size: 1.5rem; margin: 0 0 4px; }
  p.sub { color: #9a9aad; margin: 0 0 22px; font-size: 0.9rem; }
  form { display: flex; gap: 8px; margin-bottom: 22px; }
  input { flex: 1; padding: 12px 14px; border-radius: 10px; border: 1px solid #262633;
          background: #13131b; color: #f2efe9; font-size: 1rem; }
  button { padding: 12px 18px; border-radius: 10px; border: 0; background: #ff2f56;
           color: #fff; font-size: 1rem; font-weight: 600; cursor: pointer; }
  button:disabled { opacity: 0.6; }
  .status { color: #9a9aad; font-size: 0.85rem; min-height: 20px; margin-bottom: 14px; }
  .card { border: 1px solid #23232f; border-radius: 14px; padding: 14px 16px; margin-bottom: 10px; background: #111118; }
  .card h2 { margin: 0 0 2px; font-size: 1.05rem; }
  .meta { color: #9a9aad; font-size: 0.85rem; }
  .row { margin-top: 8px; display: flex; flex-wrap: wrap; gap: 10px 16px; font-size: 0.9rem; }
  .row a { color: #ff8a9b; }
  .empty { color: #9a9aad; padding: 26px 0; }
  .hint { color: #6f6f80; font-size: 0.78rem; margin-top: 26px; }
</style>
</head>
<body>
<main>
  <h1>Leads</h1>
  <p class="sub">Newest 50 enquiries from the landing page. Paste the read token to load them.</p>
  <form id="f">
    <input id="t" type="password" placeholder="Read token" autocomplete="current-password" />
    <button id="b" type="submit">Load</button>
  </form>
  <div class="status" id="s"></div>
  <div id="out"></div>
  <p class="hint">The token is the LEADS_TOKEN value on the service. It is kept in this browser only, never in this page.</p>
</main>
<script>
  var tokenInput = document.getElementById("t");
  var statusEl = document.getElementById("s");
  var out = document.getElementById("out");
  var saved = localStorage.getItem("kitsune-leads-token");
  if (saved) { tokenInput.value = saved; load(saved); }

  document.getElementById("f").addEventListener("submit", function (event) {
    event.preventDefault();
    var token = tokenInput.value.trim();
    if (!token) return;
    localStorage.setItem("kitsune-leads-token", token);
    load(token);
  });

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
    });
  }

  function load(token) {
    statusEl.textContent = "Loading...";
    out.innerHTML = "";
    fetch("/leads", { headers: { Authorization: "Bearer " + token } })
      .then(function (response) {
        if (response.status === 401) throw new Error("That token was not accepted.");
        if (response.status === 503) throw new Error("Reads are not configured on the service yet.");
        if (!response.ok) throw new Error("The service answered " + response.status + ".");
        return response.json();
      })
      .then(function (data) {
        statusEl.textContent = data.count === 1 ? "1 lead" : data.count + " leads";
        if (!data.count) { out.innerHTML = '<p class="empty">No enquiries yet.</p>'; return; }
        out.innerHTML = data.leads.map(function (lead) {
          var when = lead.created_at ? new Date(lead.created_at).toLocaleString() : "";
          var phone = lead.phone ? '<a href="tel:' + esc(lead.phone) + '">' + esc(lead.phone) + "</a>" : "";
          var demo = lead.demo ? '<a href="' + esc(lead.demo) + '" target="_blank" rel="noreferrer">demo</a>' : "";
          var page = lead.page ? '<a href="' + esc(lead.page) + '" target="_blank" rel="noreferrer">page</a>' : "";
          return '<article class="card"><h2>' + esc(lead.name) + "</h2>" +
            '<div class="meta">' + esc(lead.business || "no business given") + " · " + esc(lead.niche || "no niche") + " · " + esc(when) + "</div>" +
            '<div class="row"><span>' + phone + "</span><span>" + demo + "</span><span>" + page + "</span></div></article>";
        }).join("");
      })
      .catch(function (error) {
        statusEl.textContent = error.message;
      });
  }
</script>
</body>
</html>"""


@router.get("/leads")
async def list_leads(
    request: Request,
    authorization: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
):
    """The newest 50 leads, for him only.

    Called with a bearer token it answers JSON (what a script wants). Opened in
    a browser with no token it returns a small page that asks for the token and
    renders the same list readably, so he never has to read raw JSON on a phone.
    """
    if not authorization:
        return HTMLResponse(LEADS_PAGE)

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
