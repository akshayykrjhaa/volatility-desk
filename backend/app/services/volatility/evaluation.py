"""Score forecasts and calibrate price ranges using only past information."""

from dataclasses import dataclass
from typing import Literal

import numpy as np

from app.services.volatility.constants import MIN_CALIBRATION, MIN_TESTS
from app.services.volatility.estimators import Array

Verdict = Literal["better", "worse", "no_clear_difference"]


@dataclass(frozen=True)
class Score:
    qlike: float
    improvement: float  # benchmark loss minus model loss; positive is better
    t_stat: float
    verdict: Verdict
    bias_pct: float
    n: int


@dataclass(frozen=True)
class Band:
    level: float
    multiplier: float  # times forecast sigma, in log-return space
    hits: int | None
    tests: int | None


def qlike(forecast: Array, realised: Array) -> Array:
    """Loss that ranks variance forecasts correctly even when `realised` is a noisy proxy."""
    return np.log(forecast) + realised / forecast


def hac_t_stat(diff: Array) -> tuple[float, float]:
    """Newey-West t statistic and its fixed-b 5% critical value (Kiefer-Vogelsang)."""
    n = len(diff)
    lags = int(np.ceil(1.3 * np.sqrt(n)))
    e = diff - diff.mean()
    lrv = e @ e / n
    for k in range(1, lags + 1):
        lrv += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n
    b = (lags + 1) / n
    critical = 1.96 + 2.9694 * b + 0.4160 * b**2 - 0.5324 * b**3
    if lrv <= 0:
        return 0.0, critical
    return float(diff.mean() / np.sqrt(lrv / n)), critical


def score(forecast: Array, benchmark: Array, realised: Array) -> Score | None:
    ok = np.isfinite(forecast) & np.isfinite(realised) & (benchmark > 0)
    if ok.sum() < MIN_TESTS:
        return None
    f, b, r = forecast[ok], benchmark[ok], realised[ok]
    loss = qlike(f, r)
    diff = qlike(b, r) - loss
    t, critical = hac_t_stat(diff)
    verdict: Verdict = "no_clear_difference"
    if abs(t) > critical:
        verdict = "better" if t > 0 else "worse"
    return Score(
        qlike=float(loss.mean()),
        improvement=float(diff.mean()),
        t_stat=t,
        verdict=verdict,
        bias_pct=float((np.sqrt(f.mean() / r.mean()) - 1) * 100),
        n=int(ok.sum()),
    )


def _covering_value(sorted_abs: Array, level: float) -> float:
    """Smallest past value covering `level` of new draws, with the (n+1) correction."""
    n = len(sorted_abs)
    rank = min(int(np.ceil(level * (n + 1))), n)
    return float(sorted_abs[rank - 1])


def calibrate(forecast: Array, moves: Array, h: int, level: float) -> Band:
    """`moves[i]` is the h-day log return after origin i, NaN if not finished.

    The live multiplier uses every finished window. The coverage test replays history: the
    band at origin i uses only windows that had already finished by i.
    """
    z = np.abs(moves) / np.sqrt(forecast)
    done = z[np.isfinite(z)]
    first = MIN_CALIBRATION + h - 1
    hits = sum(
        bool(done[i] <= _covering_value(np.sort(done[: i - h + 1]), level))
        for i in range(first, len(done))
    )
    tests = max(0, len(done) - first)
    enough = tests >= MIN_TESTS
    return Band(
        level=level,
        multiplier=_covering_value(np.sort(done), level),
        hits=hits if enough else None,
        tests=tests if enough else None,
    )
