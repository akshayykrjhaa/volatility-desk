"""Cached forecast and symbol search used by the routes."""

import logging

import yfinance as yf

from app.config import settings
from app.errors import DataSourceUnavailable
from app.schemas.forecast import ForecastResponse, SearchHit, SearchResponse
from app.services.cache import TTLCache
from app.services.market_data import SUPPORTED_TYPES, clean_bars, fetch_history
from app.services.volatility.engine import build_forecast

logger = logging.getLogger(__name__)
MAX_SEARCH_RESULTS = 8

_forecasts: TTLCache[ForecastResponse] = TTLCache(settings.cache_ttl_seconds)
_searches: TTLCache[SearchResponse] = TTLCache(settings.cache_ttl_seconds, max_items=512, workers=4)


def get_forecast(symbol: str) -> ForecastResponse:
    return _forecasts.get_or_compute(
        symbol, lambda: build_forecast(clean_bars(fetch_history(symbol)))
    )


def search_symbols(query: str) -> SearchResponse:
    return _searches.get_or_compute(query.lower(), lambda: _search(query))


def _search(query: str) -> SearchResponse:
    try:
        quotes = yf.Search(query, max_results=MAX_SEARCH_RESULTS, news_count=0).quotes
    except Exception as exc:
        logger.exception("Yahoo search failed")
        raise DataSourceUnavailable("Symbol search is unavailable right now.") from exc
    return SearchResponse(
        results=[
            SearchHit(
                symbol=q["symbol"],
                name=q.get("longname") or q.get("shortname") or q["symbol"],
                kind=SUPPORTED_TYPES[q["quoteType"]],
                exchange=q.get("exchDisp") or "",
            )
            for q in quotes
            if q.get("symbol") and q.get("quoteType") in SUPPORTED_TYPES
        ]
    )
