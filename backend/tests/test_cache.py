import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.errors import Busy
from app.services.cache import MAX_QUEUED, TTLCache


def test_expired_and_overflowing_items_are_rebuilt() -> None:
    calls: list[str] = []
    expired: TTLCache[int] = TTLCache(0)
    small: TTLCache[int] = TTLCache(60, max_items=1)
    for cache, keys in ((expired, "aa"), (small, "aba")):
        for key in keys:
            cache.get_or_compute(key, lambda k=key: calls.append(k) or 1)
    assert calls == ["a", "a", "a", "b", "a"]


def test_same_key_is_built_once_and_a_burst_is_refused() -> None:
    cache: TTLCache[int] = TTLCache(60)
    started, release = threading.Event(), threading.Event()
    calls: list[int] = []

    def slow() -> int:
        calls.append(1)
        started.set()
        release.wait(10)
        return 5

    with ThreadPoolExecutor(MAX_QUEUED + 1) as pool:
        first = pool.submit(cache.get_or_compute, "a", slow)
        started.wait(10)
        waiting = [pool.submit(cache.get_or_compute, "a", slow) for _ in range(MAX_QUEUED)]
        while cache._admitted._value:
            pass
        with pytest.raises(Busy):
            cache.get_or_compute("b", slow)
        release.set()
        assert [f.result(10) for f in (first, *waiting)] == [5] * (MAX_QUEUED + 1)
    assert calls == [1]


def test_a_failure_is_not_cached_and_frees_its_place() -> None:
    cache: TTLCache[int] = TTLCache(60)
    for _ in range(MAX_QUEUED + 3):
        with pytest.raises(ZeroDivisionError):
            cache.get_or_compute("a", lambda: 1 // 0)
    assert cache.get_or_compute("a", lambda: 2) == 2
