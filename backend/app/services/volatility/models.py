"""Volatility models.

Each function returns the total variance expected over the next h days, for every h in
HORIZONS. Parameters come only from the training slice; each origin then uses data up to
and including itself.
"""

import logging
import warnings
from dataclasses import dataclass

import numpy as np
from arch import arch_model

from app.services.volatility.constants import (
    BENCHMARK_WINDOW,
    EWMA_DECAY,
    EWMA_SEED_DAYS,
    HAR_MONTH,
    HAR_WEEK,
    HORIZONS,
)
from app.services.volatility.estimators import Array, forward_sum, trailing_mean

logger = logging.getLogger(__name__)
PERCENT = 100.0


@dataclass(frozen=True)
class GarchParams:
    """Parameters in decimal-return units. gamma is zero for plain GARCH."""

    omega: float
    alpha: float
    gamma: float
    beta: float

    @property
    def persistence(self) -> float:
        return self.alpha + self.gamma / 2 + self.beta


def hist_variance(returns: Array) -> Array:
    """Benchmark: the last 21 days repeat. Shape (time, horizon)."""
    return np.outer(trailing_mean(returns**2, BENCHMARK_WINDOW), HORIZONS)


def ewma_variance(returns: Array) -> Array:
    """RiskMetrics smoothing. Shape (time, horizon)."""
    sq = returns**2
    daily = np.empty(len(sq))
    level = sq[:EWMA_SEED_DAYS].mean()
    for t, value in enumerate(sq):
        level = EWMA_DECAY * level + (1 - EWMA_DECAY) * value
        daily[t] = level
    return np.outer(daily, HORIZONS)


def fit_garch(train: Array, asymmetric: bool) -> GarchParams | None:
    """Maximum likelihood with Student-t errors. None when the optimiser fails."""
    model = arch_model(
        train * PERCENT,
        mean="Zero",
        vol="GARCH",
        p=1,
        o=int(asymmetric),
        q=1,
        dist="t",
        rescale=False,
    )
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = model.fit(disp="off", show_warning=False)
    except (ValueError, np.linalg.LinAlgError) as exc:
        logger.warning("GARCH fit failed: %s", exc)
        return None
    values = fit.params
    if fit.convergence_flag != 0 or not np.isfinite(values).all():
        logger.warning("GARCH fit did not converge (flag %s)", fit.convergence_flag)
        return None
    return GarchParams(
        omega=float(values["omega"]) / PERCENT**2,
        alpha=float(values["alpha[1]"]),
        gamma=float(values["gamma[1]"]) if asymmetric else 0.0,
        beta=float(values["beta[1]"]),
    )


def garch_variance(returns: Array, params: GarchParams, first: int, n_train: int) -> Array:
    """Filter through `returns`, then project each origin from index `first` onward."""
    sq = returns**2
    shock = (params.alpha + params.gamma * (returns < 0)) * sq
    level = sq[:n_train].mean()
    one_day = np.empty(len(returns))
    for t in range(len(returns)):
        level = params.omega + shock[t] + params.beta * level
        one_day[t] = level
    return _project(one_day[first:], params)


def _project(one_day: Array, params: GarchParams) -> Array:
    out = np.empty((len(one_day), len(HORIZONS)))
    step, total = one_day, np.zeros_like(one_day)
    for day in range(1, max(HORIZONS) + 1):
        total = total + step
        if day in HORIZONS:
            out[:, HORIZONS.index(day)] = total
        step = params.omega + params.persistence * step
    return out


def har_variance(returns: Array, rv: Array, first: int, n_train: int) -> Array:
    """HAR on log range-based variance, one direct regression per horizon.

    The output is rescaled so its training average equals the training average of squared
    close-to-close returns, the quantity being forecast.
    """
    floored = np.maximum(rv, 0.01 * np.median(rv[:n_train]))
    lags = [np.log(trailing_mean(floored, w)) for w in (1, HAR_WEEK, HAR_MONTH)]
    x = np.column_stack([np.ones(len(rv)), *lags])
    out = np.empty((len(rv) - first, len(HORIZONS)))
    for j, h in enumerate(HORIZONS):
        # Targets must be complete by the last training day.
        rows = slice(HAR_MONTH - 1, n_train - h)
        target = forward_sum(floored[:n_train], h)[rows] / h
        coef, *_ = np.linalg.lstsq(x[rows], np.log(target), rcond=None)
        realised = forward_sum(returns[:n_train] ** 2, h)[rows] / h
        scale = realised.mean() / np.exp(x[rows] @ coef).mean()
        # Keep log-linear extrapolation inside twice the range seen in training.
        daily = np.clip(np.exp(x[first:] @ coef), target.min() / 2, target.max() * 2)
        out[:, j] = daily * scale * h
    return out
