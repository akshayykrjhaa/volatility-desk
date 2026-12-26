"""Simulated price bars whose true volatility is known."""

import numpy as np
import pandas as pd

from app.services.market_data import RawHistory

OMEGA, ALPHA, GAMMA, BETA = 2e-6, 0.04, 0.10, 0.89
STEPS = 78


def simulate(n: int = 2000, seed: int = 7) -> tuple[pd.DataFrame, np.ndarray]:
    """GJR-GARCH days, each traced by an intraday random walk. Returns bars, true variance."""
    rng = np.random.default_rng(seed)
    var = np.empty(n)
    rows = np.empty((n, 4))
    level, price = OMEGA / (1 - ALPHA - GAMMA / 2 - BETA), np.log(100.0)
    for t in range(n):
        var[t] = level
        path = price + np.cumsum(rng.normal(0, np.sqrt(level / STEPS), STEPS))
        full = np.concatenate([[price], path])
        rows[t] = full[0], full.max(), full.min(), full[-1]
        ret = full[-1] - price
        level = OMEGA + (ALPHA + GAMMA * (ret < 0)) * ret**2 + BETA * level
        price = full[-1]
    index = pd.bdate_range(end="2026-12-24", periods=n, tz="America/New_York")
    bars = pd.DataFrame(np.exp(rows), index=index, columns=["Open", "High", "Low", "Close"])
    return bars.assign(**{"Adj Close": bars["Close"], "Volume": 1_000_000}), var


def raw_history(bars: pd.DataFrame, **changes: object) -> RawHistory:
    values = {
        "symbol": "TEST",
        "bars": bars,
        "instrument_type": "EQUITY",
        "name": "Test Co",
        "currency": "USD",
        "exchange": "NYSE",
        "session_end": pd.Timestamp("2026-12-24 16:00", tz="America/New_York"),
        **changes,
    }
    return RawHistory(**values)
