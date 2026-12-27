"""WebSocket endpoint.

One socket per browser tab. The tab says which rooms it cares about
(`title:42` for the page it is on, `lobby` for the global activity ticker).
"""
from __future__ import annotations

import asyncio
import contextlib

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from ..db import SessionLocal
from ..realtime import manager
from ..security import user_from_token

router = APIRouter()


@router.websocket("/ws")
async def ws_endpoint(websocket: WebSocket, token: str | None = Query(default=None), rooms: str = Query(default="lobby")):
    await websocket.accept()
    requested = [r.strip() for r in rooms.split(",") if r.strip()][:8] or ["lobby"]

    user = None
    if token:
        async with SessionLocal() as session:
            user = await user_from_token(token, session)

    client = await manager.register(websocket, requested)
    pump = asyncio.create_task(manager.pump(client))
    try:
        await websocket.send_json(
            {
                "type": "hello",
                "client": client.id,
                "rooms": requested,
                "user": user.display_name if user else None,
                "watchers": {r: manager.presence(r) for r in requested},
            }
        )
        for room in requested:
            await manager.broadcast_presence(room)
        while True:
            # We do not need anything from the client, but reading keeps the
            # connection open and lets the browser's close frame through.
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    except RuntimeError:
        pass
    finally:
        pump.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await pump
        await manager.unregister(client)
