"""Daily variance measurements built from prices."""

import numpy as np
import pandas as pd

Array = np.ndarray


def log_returns(bars: pd.DataFrame) -> Array:
    return np.diff(np.log(bars["close"].to_numpy(float)))


def range_variance(bars: pd.DataFrame) -> Array:
    """Squared overnight gap plus Garman-Klass intraday variance, aligned with log_returns."""
    o, h, low, c = (np.log(bars[k].to_numpy(float)) for k in ("open", "high", "low", "close"))
    gap = o[1:] - c[:-1]
    intraday = 0.5 * (h - low) ** 2 - (2 * np.log(2) - 1) * (c - o) ** 2
    return gap**2 + intraday[1:]


def forward_sum(x: Array, h: int) -> Array:
    """Element t is x[t+1] + ... + x[t+h]; NaN where that runs past the data."""
    out = np.full(len(x), np.nan)
    if len(x) > h:
        total = np.concatenate([[0.0], np.cumsum(x)])
        out[: len(x) - h] = total[h + 1 :] - total[1 : len(x) - h + 1]
    return out


def trailing_mean(x: Array, w: int) -> Array:
    """Element t is the mean of x[t-w+1..t]; NaN until w values exist."""
    out = np.full(len(x), np.nan)
    if len(x) >= w:
        out[w - 1 :] = np.convolve(x, np.ones(w) / w, mode="valid")
    return out
