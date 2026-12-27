"""Kitsune API entrypoint."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db import Base, engine, pool_snapshot
from .realtime import manager
from .routers import auth, catalog, community, ws


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Portfolio-sized project: create tables on boot instead of Alembic.
    # A production deploy would use migrations; see README.
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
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
