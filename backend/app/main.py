"""Kitsune API entrypoint."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db import Base, engine, pool_snapshot
from .realtime import manager
from .routers import assistant, auth, catalog, community, leads, ws


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Portfolio-sized project: create tables on boot instead of Alembic.
    # A production deploy would use migrations; see README.
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # create_all only creates missing tables, so columns added to the model
        # later need saying out loud on a database that already has rows.
        from .taxonomy_sync import add_columns

        await add_columns(conn)

    # On a fresh deploy the database is empty. AUTO_SEED=1 fills it once, so a
    # new environment comes up with the catalogue instead of a blank page.
    if os.getenv("AUTO_SEED", "").lower() in {"1", "true", "yes"}:
        from sqlalchemy import func, select

        from .db import SessionLocal
        from .models import Title

        async with SessionLocal() as session:
            existing = (await session.execute(select(func.count(Title.id)))).scalar_one()
        if existing == 0:
            from .seed import seed

            await seed(keep=True)
            print("auto-seeded an empty database", flush=True)

    # Browse reads tags and demographics. A database seeded before those columns
    # existed gets them filled from AniList once; every later boot costs one
    # count query and nothing else. A failure here must not stop the app.
    try:
        from .taxonomy_sync import backfill

        filled = await backfill()
        if filled:
            print(f"taxonomy: filled tags and demographics for {filled} titles", flush=True)
    except Exception as exc:
        print(f"taxonomy backfill skipped: {type(exc).__name__}: {exc}", flush=True)

    yield
    await engine.dispose()


app = FastAPI(title="Kitsune API", version="1.0.0", lifespan=lifespan)


@app.middleware("http")
async def cache_headers(request, call_next):
    """Tell the browser how long each kind of file may be reused.

    Vite puts a content hash in every asset filename, so those never change and
    can be cached for a year. Media files keep their name when the artwork is
    replaced, so a week. HTML must not be cached, or a deploy would not reach
    anyone. Without this header the browser re-checks everything on every visit,
    which is what PageSpeed reports as "use efficient cache lifetimes".
    """
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/assets/"):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    elif path.startswith("/media/"):
        response.headers["Cache-Control"] = "public, max-age=604800"
    elif path.endswith("/") or "." not in path.rsplit("/", 1)[-1]:
        response.headers["Cache-Control"] = "no-cache"
    return response

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Retry-After"],
)

class LeadsPreflight:
    """Answer the browser's CORS preflight for the public lead form.

    The app-wide CORSMiddleware only allows the site's own origin, and it
    answers a preflight itself - with a 400 when the origin is not on its list,
    before any route runs. That is exactly what broke the landing page's POST.
    This middleware is added after it, so it sits in front of it and answers
    OPTIONS /leads directly, whatever origin the form is served from.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["method"] == "OPTIONS" and scope["path"].rstrip("/") == "/leads":
            headers = [
                (b"access-control-allow-origin", b"*"),
                (b"access-control-allow-methods", b"POST, OPTIONS"),
                (b"access-control-allow-headers", b"Content-Type"),
                (b"access-control-max-age", b"86400"),
                (b"vary", b"Origin"),
                (b"content-length", b"0"),
            ]
            await send({"type": "http.response.start", "status": 204, "headers": headers})
            await send({"type": "http.response.body", "body": b""})
            return
        await self.app(scope, receive, send)


app.add_middleware(LeadsPreflight)

app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(assistant.router)
app.include_router(community.router)
app.include_router(ws.router)
app.include_router(leads.router)

if os.path.isdir(settings.media_dir):
    app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "db_pool": pool_snapshot(),
        "realtime": manager.stats(),
        "limits": {
            "ws_queue_size": settings.ws_queue_size,
            "comments_per_minute": settings.rate_limit_per_minute // 3 or 20,
        },
    }


DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"

# Registered last on purpose: FastAPI matches routes in order, so a catch-all
# defined earlier would swallow /api/*.
if (DIST / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    def build_index_html() -> str:
        """index.html with the stylesheet inlined.

        The built CSS is one 31 KiB file, and as a <link> it blocked the first
        paint for about 150 ms on a phone (PageSpeed calls it "render-blocking
        requests"). Inlining removes the request; the JS is a module, which the
        browser already defers.
        """
        html = (DIST / "index.html").read_text()
        marker = '<link rel="stylesheet"'
        start = html.find(marker)
        if start == -1:
            return html
        end = html.find(">", start) + 1
        href_start = html.find('href="', start)
        href_end = html.find('"', href_start + 6)
        href = html[href_start + 6 : href_end]
        css_path = DIST / href.lstrip("/")
        if not css_path.is_file():
            return html
        css = css_path.read_text()
        return html[:start] + f"<style>{css}</style>" + html[end:]

    INDEX_HTML = build_index_html()

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str):
        """Single-page-app fallback: any non-API path returns index.html so
        /title/vinland-saga works on a hard refresh."""
        candidate = DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return HTMLResponse(INDEX_HTML, headers={"Cache-Control": "no-cache"})


