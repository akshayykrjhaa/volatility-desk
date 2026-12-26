"""Sliding-window request limit per client address, held in memory."""

import time
from collections import deque


class RateLimiter:
    def __init__(self, per_minute: int) -> None:
        self._limit = per_minute
        self._hits: dict[str, deque[float]] = {}

    def allow(self, client: str) -> bool:
        now = time.monotonic()
        self._hits = {k: v for k, v in self._hits.items() if now - v[-1] < 60}
        window = self._hits.setdefault(client, deque(maxlen=self._limit))
        if len(window) == self._limit and now - window[0] < 60:
            return False
        window.append(now)
        return True
