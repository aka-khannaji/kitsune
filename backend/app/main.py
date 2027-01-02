"""Kitsune API entrypoint."""
from __future__ import annotations

import asyncio
import json
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from . import meta
from .config import settings
from .db import Base, engine, get_session, pool_snapshot
from .graphql_api import graphql_router
from .models import Title, User
from .security import optional_user
from .realtime import manager
from .routers import assistant, auth, catalog, community, leads, ws


# How long startup may spend waiting for the database before it starts serving
# anyway. Neon's free tier suspends an idle database, so the first connection
# after a deploy can take a few seconds. That wait belongs to startup, not to
# whoever happens to open a title page first.
STARTUP_DB_TIMEOUT = float(os.getenv("STARTUP_DB_TIMEOUT_SECONDS", "25"))


async def _prepare_database() -> bool:
    """Create the tables and prove the pool works, retrying while the database wakes.

    Returns True once the database answered. On False the app still starts: it
    serves the shell and the API answers clean errors, which is better than a
    boot failure that leaves the whole site down.
    """
    deadline = time.monotonic() + STARTUP_DB_TIMEOUT
    delay = 0.25
    attempt = 0
    while True:
        attempt += 1
        started = time.monotonic()
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
                # create_all only creates missing tables, so columns added to the
                # model later need saying out loud on a database that already has rows.
                from .taxonomy_sync import add_columns

                await add_columns(conn)
                await conn.execute(text("SELECT 1"))
        except Exception as exc:  # noqa: BLE001 - any failure here means "not yet"
            if time.monotonic() >= deadline:
                print(
                    f"database unavailable after {attempt} attempts: {type(exc).__name__}: {exc}",
                    flush=True,
                )
                return False
            await asyncio.sleep(delay)
            delay = min(delay * 2, 2.0)
            continue
        print(
            f"database ready in {int((time.monotonic() - started) * 1000)}ms (attempt {attempt})",
            flush=True,
        )
        return True


async def _wait_until_ready(request: Request, timeout: float = 3.0) -> None:
    """Wait a moment for startup to finish, then carry on regardless.

    A request that lands during the startup window should be slow, not broken.
    """
    event = getattr(request.app.state, "ready", None)
    if event is None or event.is_set():
        return
    try:
        await asyncio.wait_for(event.wait(), timeout=timeout)
    except asyncio.TimeoutError:
        pass


# Returned by _title_for_meta when the database could not answer at all, so the
# caller can tell "this title does not exist" (404) from "try again in a second".
_UNAVAILABLE = object()


async def _title_for_meta(request: Request, session: AsyncSession, slug: str):
    """One title for the <head>, without ever turning a cold database into a 500."""
    await _wait_until_ready(request)
    for attempt in (1, 2):
        try:
            return (
                await session.execute(select(Title).where(Title.slug == slug))
            ).scalars().first()
        except Exception as exc:  # noqa: BLE001 - a connection that is not there yet
            # A failed statement leaves the session's transaction unusable, so roll
            # back before the retry or the next query fails too.
            await session.rollback()
            if attempt == 2:
                print(f"title meta lookup failed: {type(exc).__name__}: {exc}", flush=True)
                return _UNAVAILABLE
            await asyncio.sleep(0.4)
    return _UNAVAILABLE


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Readiness gate. Requests that arrive during startup wait on this briefly
    # instead of hitting a half-initialised app.
    app.state.ready = asyncio.Event()

    # Portfolio-sized project: create tables on boot instead of Alembic.
    # A production deploy would use migrations; see README.
    await _prepare_database()

    # Build the GraphQL schema now, not on the first request: a broken schema
    # should stop a deploy at startup, not appear as a 500 on a title page.
    from .graphql_api import warm_schema

    schema_started = time.monotonic()
    sdl_size = warm_schema()
    print(
        f"graphql schema ready in {int((time.monotonic() - schema_started) * 1000)}ms "
        f"({sdl_size} characters of SDL)",
        flush=True,
    )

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

    # Ask's semantic half reads one vector per title. A seed or an import adds
    # rows with none, so the index is topped up after boot instead of being
    # left to whoever remembers to run the one-off script. A complete index
    # costs one SELECT here; nothing is re-embedded that already has a vector.
    async def _sync_vectors() -> None:
        try:
            from .db import SessionLocal
            from .vector_store import sync_index

            total = 0
            # An import can leave thousands of rows without a vector, so this
            # keeps asking until nothing is missing rather than stopping at one
            # batch. A complete index returns 0 on the first round.
            for _ in range(40):
                async with SessionLocal() as session:
                    filled = await sync_index(session)
                if not filled:
                    break
                total += filled
                print(f"vectors: embedded {filled} titles ({total} this boot)", flush=True)
        except Exception as exc:  # noqa: BLE001 - Ask works without vectors
            print(f"vector sync skipped: {type(exc).__name__}: {exc}", flush=True)

    vector_task = asyncio.create_task(_sync_vectors())

    # The demo seed is 78 titles. When AUTO_IMPORT asks for it and the catalogue
    # is still that small, pull the real one from AniList once, in the
    # background: "fetch" lands the rows and leaves embedding to the sync above
    # on the next boot, "all" does both. Either way the flag is only read here.
    auto_import = (os.getenv("AUTO_IMPORT") or "").strip().lower()
    if auto_import in {"1", "fetch", "all"}:

        async def _import_catalogue() -> None:
            try:
                from sqlalchemy import func, select

                from .db import SessionLocal
                from .models import Title
                from scripts.import_anilist import fetch, row_from, token_estimate, upsert

                async with SessionLocal() as session:
                    count = (await session.execute(select(func.count(Title.id)))).scalar_one()
                if count >= 1000:
                    print(f"catalogue import skipped: {count} titles already", flush=True)
                    return
                catalogue = await asyncio.to_thread(fetch, 2000)
                rows = [
                    row_from(item, catalogue.buckets.get(int(item["id"]), []))
                    for item in catalogue.media.values()
                ]
                print(
                    f"catalogue import: fetched {len(rows)} titles, "
                    f"embedding estimate {token_estimate(rows):,} tokens",
                    flush=True,
                )
                await upsert(rows, embed=auto_import == "all")
            except Exception as exc:  # noqa: BLE001 - a failed import must not stop the app
                print(f"catalogue import failed: {type(exc).__name__}: {exc}", flush=True)

        app.state.import_task = asyncio.create_task(_import_catalogue())

    # Everything above is done: open the gate.
    app.state.ready.set()

    yield
    vector_task.cancel()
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
        # Poster and banner filenames carry the AniList id and do not change, so
        # a repeat visit should not revalidate them at all. A week bounds how
        # long replaced artwork can stay stale.
        response.headers["Cache-Control"] = "public, max-age=604800, immutable"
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

# GraphQL sits beside the REST routes, not in front of them: /graphql answers
# the same catalogue and community questions in one request. The REST endpoints
# are untouched, so a client can use either one.
app.include_router(graphql_router, prefix="/graphql")

if os.path.isdir(settings.media_dir):
    app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")


@app.get("/api/health")
async def health(request: Request):
    ready = getattr(request.app.state, "ready", None)
    return {
        "status": "ok",
        "ready": bool(ready and ready.is_set()),
        "db_pool": pool_snapshot(),
        "realtime": manager.stats(),
        "limits": {
            "ws_queue_size": settings.ws_queue_size,
            "comments_per_minute": settings.rate_limit_per_minute // 3 or 20,
        },
    }


# One home payload, rebuilt at most every 20 seconds. The rows change when the
# catalogue is re-seeded, not per request, and this keeps the HTML route from
# running five queries on every visit.
_HOME_PAYLOAD: dict = {"at": 0.0, "payload": None}


async def _home_payload(session) -> dict | None:
    import time as _time

    from .routers import catalog as catalog_router

    now = _time.monotonic()
    if _HOME_PAYLOAD["payload"] is not None and now - _HOME_PAYLOAD["at"] < 20:
        return _HOME_PAYLOAD["payload"]
    try:
        payload = await catalog_router.build_home(session, None)
    except Exception as exc:  # a cold database must not break the HTML
        print(f"[home] inline payload skipped: {type(exc).__name__}: {exc}", flush=True)
        return _HOME_PAYLOAD["payload"]
    if hasattr(payload, "model_dump"):
        payload = payload.model_dump(mode="json")
    _HOME_PAYLOAD["payload"] = payload
    _HOME_PAYLOAD["at"] = now
    return payload


# The airing band sits in the largest block of the phone viewport, so its
# heading is the largest thing painted on the home page. Waiting for its own
# request put that paint a round trip behind the rest of the page.
_AIRING_PAYLOAD: dict = {"at": 0.0, "payload": None}


async def _airing_payload(session) -> dict | None:
    now = time.monotonic()
    if _AIRING_PAYLOAD["payload"] is not None and now - _AIRING_PAYLOAD["at"] < 20:
        return _AIRING_PAYLOAD["payload"]
    try:
        from . import airing as airing_schedule

        payload = await airing_schedule.calendar(session, 7)
    except Exception as exc:  # the band renders nothing rather than breaking
        print(f"[home] inline airing skipped: {type(exc).__name__}: {exc}", flush=True)
        return _AIRING_PAYLOAD["payload"]
    if hasattr(payload, "model_dump"):
        payload = payload.model_dump(mode="json")
    _AIRING_PAYLOAD["payload"] = payload
    _AIRING_PAYLOAD["at"] = now
    return payload


def _inline_script(element_id: str, payload) -> str:
    data = json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")
    return (
        '<script id="' + element_id + '" type="application/json">' + data + "</script>"
    )


async def _inject_home_payload(html: str, session, user) -> str:
    if user is not None:
        return html
    # A sleeping instance wakes on the first HTML request, and the database is
    # cold with it. Waiting for the payload there would hold the whole page
    # blank, so the shell goes out now and the payload is only inlined when it
    # is quick: the browser then has the nav, the header and the search while
    # the catalogue wakes behind it, and the retries in useHome finish the job.
    try:
        payload = await asyncio.wait_for(_home_payload(session), timeout=0.4)
    except Exception:  # timeout, cold database, anything: serve the shell
        return html
    if not payload:
        return html
    hero = (payload.get("hero") or [{}])[0]
    art = hero.get("banner") or hero.get("poster")
    head_extra = ""
    if art:
        head_extra = (
            f'<link rel="preload" as="image" href="{art}" fetchpriority="high" />'
        )
    block = _inline_script("kitsune-home", payload)
    try:
        airing = await asyncio.wait_for(_airing_payload(session), timeout=0.3)
    except Exception:
        airing = None
    if airing:
        block += _inline_script("kitsune-airing", airing)
    return html.replace("</head>", head_extra + "</head>", 1).replace("</body>", block + "</body>", 1)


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

    @app.get("/manifest.webmanifest", include_in_schema=False)
    async def manifest():
        """The web app manifest. An explicit route because a manifest served as
        text/plain is ignored by Chrome, and the SPA catch-all would guess."""
        path = DIST / "manifest.webmanifest"
        if not path.is_file():
            raise HTTPException(404, "No manifest in this build")
        return FileResponse(
            path,
            media_type="application/manifest+json",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    @app.get("/service-worker.js", include_in_schema=False)
    async def service_worker():
        """The service worker, always revalidated.

        A cached worker is a cached deploy: the browser must see the new file
        on every update check, so this is the one asset that is never cached.
        """
        path = DIST / "service-worker.js"
        if not path.is_file():
            raise HTTPException(404, "No service worker in this build")
        return FileResponse(
            path,
            media_type="application/javascript",
            headers={
                "Cache-Control": "no-cache, must-revalidate",
                "Service-Worker-Allowed": "/",
            },
        )

    @app.get("/robots.txt", include_in_schema=False)
    async def robots_txt(request: Request):
        base = str(request.base_url).rstrip("/")
        return PlainTextResponse(meta.robots_txt(base), headers={"Cache-Control": "public, max-age=3600"})

    @app.get("/sitemap.xml", include_in_schema=False)
    async def sitemap_xml(request: Request, session: AsyncSession = Depends(get_session)):
        base = str(request.base_url).rstrip("/")
        rows = await session.execute(select(Title.slug).order_by(Title.popularity.desc().nullslast()))
        slugs = [slug for (slug,) in rows.all()]
        return Response(
            meta.sitemap_xml(base, slugs),
            media_type="application/xml",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    ICON_DIR = Path(settings.media_dir)

    @app.get("/favicon.ico", include_in_schema=False)
    async def favicon():
        icon = ICON_DIR / "favicon-32.png"
        if icon.is_file():
            return FileResponse(icon, media_type="image/png")
        return Response(status_code=204)

    @app.get("/apple-touch-icon.png", include_in_schema=False)
    async def apple_touch_icon():
        icon = ICON_DIR / "apple-touch-icon.png"
        if icon.is_file():
            return FileResponse(icon, media_type="image/png")
        return Response(status_code=204)

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(
        full_path: str,
        request: Request,
        session: AsyncSession = Depends(get_session),
        user: User | None = Depends(optional_user),
    ):
        """Single-page-app fallback.

        Every route gets the same bundle, but not the same <head>: a crawler
        building a link preview never runs the JavaScript, so the title, the
        description, the Open Graph image and the JSON-LD are written into the
        HTML here, per route, before it leaves the server.
        """
        candidate = DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)

        base = str(request.base_url).rstrip("/")
        path = "/" + full_path.strip("/") if full_path.strip("/") else "/"
        status = 200
        parts = [piece for piece in path.split("/") if piece]

        if len(parts) == 2 and parts[0] in {"title", "watch"}:
            title = await _title_for_meta(request, session, parts[1])
            if title is _UNAVAILABLE:
                # The database has not answered yet. The page itself still loads and
                # the app fetches the title on its own, so the <head> falls back to
                # the site's own description. A 200, not a 500: nothing is broken.
                page = meta.page_for_static("/", base)
            elif title is None:
                page = meta.page_for_missing(path, base)
                status = 404
            else:
                page = meta.page_for_title(title, base)
        elif len(parts) == 2 and parts[0] == "collection":
            # One collection page. Its <head> is the landing's: the collection
            # name is only known to the browser after the fetch, and a wrong
            # title is worse than a general one.
            page = meta.page_for_static("/collections", base)
        elif path in meta.STATIC_PAGES:
            page = meta.page_for_static(path, base)
        else:
            page = meta.page_for_missing(path, base)
            status = 404

        html = meta.inject(INDEX_HTML, page, base)

        # The home page's data goes into the HTML itself. Without this the first
        # paint waits for the bundle, then for /api/catalog/home, then for the
        # hero image: three round trips before the largest element is on screen.
        # Only for "/" and only for a signed-out visitor - the payload carries
        # per-user rows for a signed-in one, so it must not be shared.
        if path == "/":
            try:
                html = await _inject_home_payload(html, session, user)
            except Exception as exc:  # never break the page for a warm-up
                print(f"[home] inline payload failed: {type(exc).__name__}: {exc}", flush=True)

        return HTMLResponse(
            html,
            status_code=status,
            headers={"Cache-Control": "no-cache"},
        )


