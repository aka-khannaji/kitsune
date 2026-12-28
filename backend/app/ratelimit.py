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


class TokenPacer:
    """Spends a tokens-per-minute budget, waiting briefly when it is short.

    Providers reject a request with 429 when their tokens-per-minute limit is
    exceeded, and one Ask Kitsune answer is a few thousand tokens, so a burst of
    three questions can trip it. This waits for budget instead of firing and
    failing, and gives up when the wait would be longer than `max_wait` so the
    caller can try another provider.
    """

    def __init__(self, per_minute: int) -> None:
        self.capacity = float(per_minute)
        self.rate = per_minute / 60.0
        self.tokens = float(per_minute)
        self.updated = time.monotonic()
        self.lock = asyncio.Lock()

    async def spend(self, amount: float, max_wait: float = 12.0) -> bool:
        async with self.lock:
            now = time.monotonic()
            self.tokens = min(self.capacity, self.tokens + (now - self.updated) * self.rate)
            self.updated = now

            if self.tokens >= amount:
                self.tokens -= amount
                return True

            wait_for = (amount - self.tokens) / self.rate
            if wait_for > max_wait:
                return False
            await asyncio.sleep(wait_for)
            now = time.monotonic()
            self.tokens = min(self.capacity, self.tokens + (now - self.updated) * self.rate)
            self.updated = now
            self.tokens = max(0.0, self.tokens - amount)
            return True

    async def charge(self, amount: float) -> None:
        """Record tokens a call actually used, after the fact.

        spend() has to guess the size of a request before it is sent, and a
        guess for a whole answer (prompt plus completion) can be most of a
        minute's allowance, so a second question in the same minute is refused
        for no real reason. Callers now reserve a small amount with spend(),
        then charge the usage the provider reports here.
        """
        if amount <= 0:
            return
        async with self.lock:
            now = time.monotonic()
            self.tokens = min(self.capacity, self.tokens + (now - self.updated) * self.rate)
            self.updated = now
            self.tokens = max(0.0, self.tokens - amount)
