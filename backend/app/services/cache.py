"""Small in-process TTL cache with a bound on concurrent and queued work."""

import threading
import time
from collections import OrderedDict
from collections.abc import Callable

from app.errors import Busy

MAX_QUEUED = 6


class TTLCache[T]:
    def __init__(self, ttl_seconds: float, max_items: int = 128, workers: int = 1) -> None:
        self._ttl = ttl_seconds
        self._max = max_items
        self._items: OrderedDict[str, tuple[float, T]] = OrderedDict()
        self._guard = threading.Lock()
        self._running = threading.Semaphore(workers)
        self._admitted = threading.BoundedSemaphore(workers + MAX_QUEUED)

    def _lookup(self, key: str) -> tuple[T] | None:
        with self._guard:
            entry = self._items.get(key)
            fresh = entry is not None and time.monotonic() - entry[0] < self._ttl
            return (entry[1],) if entry and fresh else None

    def _store(self, key: str, value: T) -> None:
        with self._guard:
            self._items[key] = (time.monotonic(), value)
            self._items.move_to_end(key)
            while len(self._items) > self._max:
                self._items.popitem(last=False)

    def get_or_compute(self, key: str, compute: Callable[[], T]) -> T:
        if hit := self._lookup(key):
            return hit[0]
        # Refuse early so a burst cannot hold every server thread.
        if not self._admitted.acquire(blocking=False):
            raise Busy("Too many forecasts are being built right now. Try again in a minute.")
        try:
            with self._running:
                if hit := self._lookup(key):  # built while this request waited
                    return hit[0]
                value = compute()
                self._store(key, value)
                return value
        finally:
            self._admitted.release()
