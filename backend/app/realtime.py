"""WebSocket fan-out.

Design notes (these are the parts worth talking about in an interview):

* One `Client` per socket, each with its own bounded queue. A slow consumer can
  never stall the broadcaster: `broadcast` is a synchronous put, and when a
  queue is full the oldest frame is dropped and the drop is counted.
* Room membership lives in a plain dict guarded by one asyncio lock; the lock is
  only held for set mutation, never across a send.
* Presence is derived from room membership, so "N watching" costs no query.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import time
import uuid
from dataclasses import dataclass, field

from fastapi import WebSocket

from .config import settings


@dataclass(eq=False)  # eq=False keeps the default identity hash, so Client can go in a set
class Client:
    id: str
    ws: WebSocket
    queue: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(maxsize=settings.ws_queue_size))
    dropped: int = 0
    rooms: set[str] = field(default_factory=set)


class ConnectionManager:
    def __init__(self) -> None:
        self._rooms: dict[str, set[Client]] = {}
        self._lock = asyncio.Lock()
        self.frames_sent = 0
        self.frames_dropped = 0

    async def register(self, ws: WebSocket, rooms: list[str]) -> Client:
        client = Client(id=uuid.uuid4().hex[:8], ws=ws)
        async with self._lock:
            for room in rooms:
                self._rooms.setdefault(room, set()).add(client)
                client.rooms.add(room)
        return client

    async def unregister(self, client: Client) -> None:
        async with self._lock:
            for room in list(client.rooms):
                members = self._rooms.get(room)
                if members:
                    members.discard(client)
                    if not members:
                        self._rooms.pop(room, None)
        for room in client.rooms:
            await self.broadcast_presence(room)

    async def rooms_for(self, client: Client) -> list[str]:
        async with self._lock:
            return list(client.rooms)

    def presence(self, room: str) -> int:
        return len(self._rooms.get(room, ()))

    def broadcast(self, room: str, event: dict) -> int:
        """Sync, non-blocking fan-out. Returns how many sockets got the frame."""
        members = self._rooms.get(room)
        if not members:
            return 0
        payload = json.dumps({"room": room, "ts": int(time.time() * 1000), **event})
        sent = 0
        for client in list(members):
            try:
                client.queue.put_nowait(payload)
                sent += 1
            except asyncio.QueueFull:
                with contextlib.suppress(asyncio.QueueEmpty):
                    client.queue.get_nowait()
                client.dropped += 1
                self.frames_dropped += 1
                with contextlib.suppress(asyncio.QueueFull):
                    client.queue.put_nowait(payload)
        self.frames_sent += sent
        return sent

    async def broadcast_presence(self, room: str) -> None:
        if not room.startswith("title:"):
            return
        self.broadcast(room, {"type": "presence", "watchers": self.presence(room)})

    async def pump(self, client: Client) -> None:
        """Drain one client's queue onto its socket."""
        while True:
            payload = await client.queue.get()
            await client.ws.send_text(payload)

    def stats(self) -> dict:
        return {
            "rooms": len(self._rooms),
            "clients": len({c.id for members in self._rooms.values() for c in members}),
            "frames_sent": self.frames_sent,
            "frames_dropped": self.frames_dropped,
        }


manager = ConnectionManager()
