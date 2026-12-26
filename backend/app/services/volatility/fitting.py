"""Run independent GARCH fits on a few worker processes."""

import os
import threading
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool

from app.services.volatility.estimators import Array
from app.services.volatility.models import GarchParams, fit_garch

MAX_WORKERS = 6

_pool: ProcessPoolExecutor | None = None
_lock = threading.Lock()


def _get_pool() -> ProcessPoolExecutor:
    global _pool
    with _lock:
        if _pool is None:
            workers = max(1, min(MAX_WORKERS, (os.cpu_count() or 2) // 2))
            _pool = ProcessPoolExecutor(max_workers=workers)
        return _pool


def shutdown() -> None:
    global _pool
    with _lock:
        if _pool is not None:
            _pool.shutdown(cancel_futures=True)
        _pool = None


def fit_all(trains: list[Array], asymmetric: bool) -> list[GarchParams | None]:
    """Fit every training window. Results keep the input order."""
    flags = [asymmetric] * len(trains)
    try:
        return list(_get_pool().map(fit_garch, trains, flags, chunksize=4))
    except BrokenProcessPool:
        shutdown()  # a worker was killed; start clean and try once more
        return list(_get_pool().map(fit_garch, trains, flags, chunksize=4))
