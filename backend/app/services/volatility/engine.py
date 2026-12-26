"""Turn a cleaned price history into the forecast the API returns."""

import numpy as np

from app.errors import UnusableData
from app.schemas.forecast import (
    ForecastResponse,
    HorizonForecast,
    Instrument,
    ModelRow,
    PricePoint,
    PriceRange,
    TrackPoint,
)
from app.services.market_data import PriceHistory
from app.services.volatility.backtest import WalkForward, walk_forward
from app.services.volatility.constants import BENCHMARK, COMBINED, HORIZONS, LEVELS, MODELS
from app.services.volatility.estimators import Array, forward_sum, log_returns, range_variance
from app.services.volatility.evaluation import calibrate, score

CHART_PRICES = 126
CHART_TRACK = 504


def build_forecast(history: PriceHistory) -> ForecastResponse:
    returns = log_returns(history.bars)
    run = walk_forward(returns, range_variance(history.bars))
    if not np.isfinite(run.variance[COMBINED]).all() or (run.variance[COMBINED] <= 0).any():
        raise UnusableData(f"The models gave no valid forecast for {history.symbol}.")

    notes = list(history.notes)
    if run.failed_fits:
        notes.append(
            f"{run.failed_fits} model re-estimations did not converge. The previous estimates "
            "were kept, or that model was left out of the average."
        )
    raw = history.raw_close
    return ForecastResponse(
        instrument=Instrument(
            symbol=history.symbol,
            name=history.name,
            kind=history.kind,
            currency=history.currency,
            exchange=history.exchange,
            days_per_year=history.days_per_year,
        ),
        as_of=raw.index[-1].date(),
        last_price=history.last_price,
        history_start=raw.index[0].date(),
        history_days=len(raw),
        prices=[
            PricePoint(day=d.date(), close=float(p)) for d, p in raw.iloc[-CHART_PRICES:].items()
        ],
        horizons=[_horizon(history, returns, run, j) for j in range(len(HORIZONS))],
        notes=notes,
    )


def _horizon(history: PriceHistory, returns: Array, run: WalkForward, j: int) -> HorizonForecast:
    h = HORIZONS[j]
    per_year = history.days_per_year / h
    realised = forward_sum(returns**2, h)[run.origins]
    moves = forward_sum(returns, h)[run.origins]
    combined = run.variance[COMBINED][:, j]
    benchmark = run.variance[BENCHMARK][:, j]
    vol = np.sqrt(combined * per_year) * 100
    finished = np.isfinite(realised)

    # returns[i] ends on bar i + 1
    days = history.raw_close.index[1:][run.origins]
    realised_vol = np.sqrt(realised * per_year) * 100
    track = [
        TrackPoint(day=days[i].date(), forecast=float(vol[i]), realised=float(realised_vol[i]))
        for i in np.flatnonzero(finished)[-CHART_TRACK:]
    ]
    return HorizonForecast(
        days=h,
        volatility=float(vol[-1]),
        benchmark_volatility=float(np.sqrt(benchmark[-1] * per_year) * 100),
        percentile=float((vol[:-1] < vol[-1]).mean() * 100),
        ranges=[_range(history, combined, moves, h, level) for level in LEVELS],
        models=[_model_row(run, realised, benchmark, name, j, per_year) for name in MODELS],
        independent_windows=int(finished.sum() // h),
        track=track,
    )


def _range(
    history: PriceHistory, variance: Array, moves: Array, h: int, level: float
) -> PriceRange:
    band = calibrate(variance, moves, h, level)
    width = band.multiplier * np.sqrt(variance[-1])
    return PriceRange(
        level=level,
        low=float(history.last_price * np.exp(-width)),
        high=float(history.last_price * np.exp(width)),
        hits=band.hits,
        tests=band.tests,
    )


def _model_row(
    run: WalkForward, realised: Array, benchmark: Array, name: str, j: int, per_year: float
) -> ModelRow:
    forecast = run.variance[name][:, j]
    current = forecast[-1]
    result = score(forecast, benchmark, realised)
    is_benchmark = name == BENCHMARK
    return ModelRow(
        model=name,
        volatility=float(np.sqrt(current * per_year) * 100) if np.isfinite(current) else None,
        improvement=result.improvement if result and not is_benchmark else None,
        t_stat=result.t_stat if result and not is_benchmark else None,
        verdict=result.verdict if result and not is_benchmark else None,
        bias_pct=result.bias_pct if result else None,
        tests=result.n if result else None,
    )
