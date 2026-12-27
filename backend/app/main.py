"""Kitsune API entrypoint."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db import Base, engine, pool_snapshot
from .realtime import manager
from .routers import assistant, auth, catalog, community, ws


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Portfolio-sized project: create tables on boot instead of Alembic.
    # A production deploy would use migrations; see README.
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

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

    yield
    await engine.dispose()


app = FastAPI(title="Kitsune API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Retry-After"],
)

app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(assistant.router)
app.include_router(community.router)
app.include_router(ws.router)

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

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str):
        """Single-page-app fallback: any non-API path returns index.html so
        /title/vinland-saga works on a hard refresh."""
        candidate = DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(DIST / "index.html")


