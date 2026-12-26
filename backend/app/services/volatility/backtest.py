"""Walk-forward forecasts. The last origin is the live forecast."""

from dataclasses import dataclass

import numpy as np

from app.errors import UnusableData
from app.services.volatility.constants import (
    BENCHMARK,
    COMBINED,
    HORIZONS,
    MAX_BLOCKS,
    MAX_TRAIN,
    MEMBERS,
    MIN_BLOCKS,
    MIN_TRAIN,
    REFIT_EVERY,
)
from app.services.volatility.estimators import Array
from app.services.volatility.fitting import fit_all
from app.services.volatility.models import (
    GarchParams,
    ewma_variance,
    garch_variance,
    har_variance,
    hist_variance,
)

MIN_RETURNS = MIN_TRAIN + MIN_BLOCKS * REFIT_EVERY


@dataclass(frozen=True)
class WalkForward:
    origins: Array  # index into returns; the information set is returns[: origin + 1]
    variance: dict[str, Array]  # model -> (origin, horizon); NaN where unavailable
    failed_fits: int


def _latest(params: list[GarchParams | None]) -> GarchParams | None:
    """A failed refit keeps the previous parameters."""
    return next((p for p in reversed(params) if p is not None), None)


def walk_forward(returns: Array, rv: Array) -> WalkForward:
    n = len(returns)
    if n < MIN_RETURNS:
        raise UnusableData(
            f"Only {n} days of price history are usable. At least {MIN_RETURNS} are needed "
            "to fit the models and then test them."
        )
    blocks = min(MAX_BLOCKS, (n - MIN_TRAIN) // REFIT_EVERY)
    starts = [n - 1 - REFIT_EVERY * k for k in range(blocks, -1, -1)]
    origins = np.arange(starts[0], n)

    lows = [max(0, start + 1 - MAX_TRAIN) for start in starts]
    trains = [returns[lo : start + 1] for lo, start in zip(lows, starts, strict=True)]
    fits = {"garch": fit_all(trains, asymmetric=False), "gjr": fit_all(trains, asymmetric=True)}
    failed = sum(p is None for params in fits.values() for p in params)

    pieces: dict[str, list[Array]] = {"garch": [], "gjr": [], "har": []}
    for i, (lo, start) in enumerate(zip(lows, starts, strict=True)):
        stop = min(start + REFIT_EVERY, n)
        window, n_train = returns[lo:stop], start + 1 - lo
        for name, params in fits.items():
            current = _latest(params[: i + 1])
            pieces[name].append(
                garch_variance(window, current, n_train - 1, n_train)
                if current
                else np.full((stop - start, len(HORIZONS)), np.nan)
            )
        pieces["har"].append(har_variance(window, rv[lo:stop], n_train - 1, n_train))

    members = {
        "ewma": ewma_variance(returns)[origins],
        **{name: np.vstack(parts) for name, parts in pieces.items()},
    }
    # EWMA and HAR always exist, so the average is always defined.
    combined = np.nanmean(np.stack([members[m] for m in MEMBERS]), axis=0)
    variance = {COMBINED: combined, **members, BENCHMARK: hist_variance(returns)[origins]}
    return WalkForward(origins=origins, variance=variance, failed_fits=failed)
