"""One tiny token bucket, shared by two features.

Comments need it (a person can double-click "Post"), and so does Ask Kitsune
(the free AI quota is small, so one browser must not spend it all). Keeping the
class in its own file means neither feature owns it.

A token bucket in one sentence: a bucket holds `capacity` tokens, refills at a
fixed rate, and every request spends one. Empty bucket means "slow down".
"""
from __future__ import annotations

import asyncio
import time


class TokenBucket:
    def __init__(self, per_minute: int) -> None:
        self.capacity = per_minute
        self.rate = per_minute / 60.0
        self._state: dict[str, tuple[float, float]] = {}
        # asyncio.Lock because two requests can arrive in the same event-loop tick.
        self._lock = asyncio.Lock()

    async def take(self, key: str, cost: float = 1.0) -> bool:
        async with self._lock:
            now = time.monotonic()
            tokens, last = self._state.get(key, (self.capacity, now))
            tokens = min(self.capacity, tokens + (now - last) * self.rate)
            if tokens < cost:
                self._state[key] = (tokens, now)
                return False
            self._state[key] = (tokens - cost, now)
            return True
