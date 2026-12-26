"""API response models. Volatilities are annualised percentages; prices are as traded."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ApiModel(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False)


class Instrument(ApiModel):
    symbol: str
    name: str
    kind: str
    currency: str
    exchange: str
    days_per_year: int


class PricePoint(ApiModel):
    day: date
    close: float


class PriceRange(ApiModel):
    level: float
    low: float
    high: float
    hits: int | None
    tests: int | None


class ModelRow(ApiModel):
    model: str
    volatility: float | None
    improvement: float | None
    t_stat: float | None
    verdict: Literal["better", "worse", "no_clear_difference"] | None
    bias_pct: float | None
    tests: int | None


class TrackPoint(ApiModel):
    day: date
    forecast: float
    realised: float


class HorizonForecast(ApiModel):
    days: int
    volatility: float
    benchmark_volatility: float
    percentile: float
    ranges: list[PriceRange]
    models: list[ModelRow]
    independent_windows: int
    track: list[TrackPoint]


class ForecastResponse(ApiModel):
    instrument: Instrument
    as_of: date
    last_price: float
    history_start: date
    history_days: int
    prices: list[PricePoint]
    horizons: list[HorizonForecast]
    notes: list[str]


class SearchHit(ApiModel):
    symbol: str
    name: str
    kind: str
    exchange: str


class SearchResponse(ApiModel):
    results: list[SearchHit]


class ErrorBody(ApiModel):
    code: str
    message: str
