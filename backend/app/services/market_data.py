"""Download daily bars from Yahoo Finance and clean them.

Everything downstream trusts the output of `clean_bars`, so anything doubtful is
dropped, reported in `notes`, or refused here.
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, tzinfo

import numpy as np
import pandas as pd
import yfinance as yf
from yfinance.exceptions import YFPricesMissingError, YFRateLimitError, YFTickerMissingError

from app.errors import DataSourceUnavailable, SymbolNotFound, UnsupportedInstrument, UnusableData

logger = logging.getLogger(__name__)

HISTORY_PERIOD = "10y"
CRYPTO = "CRYPTOCURRENCY"
SUPPORTED_TYPES = {"EQUITY": "Stock", "ETF": "ETF", "INDEX": "Index", CRYPTO: "Crypto"}
CRYPTO_DAYS_PER_YEAR = 365
MARKET_DAYS_PER_YEAR = 252

SETTLE_DELAY = timedelta(minutes=30)  # Yahoo quotes can lag the closing auction
STALE_WARNING_DAYS = 7
STALE_LIMIT_DAYS = 30
MAX_UNCHANGED_SHARE = 0.20
CRYPTO_JUMP = 0.60
MARKET_JUMP = 0.35
CRYPTO_MAX_GAP_DAYS = 3
MARKET_MAX_GAP_DAYS = 14  # longer than the longest exchange holidays
# Overnight drops beyond this (about a third) are nearly always demergers or missed splits.
CORPORATE_ACTION_GAP = -0.40
# ...unless the price was already swinging this much a day, as GME was in January 2021.
CALM_DAILY_MOVE = 0.15
CALM_WINDOW = 21
REPORTED_JUMP_DAYS = 1260  # the longest stretch the models train on
# Corrupt feeds swing wildly on many days. Even SHIB and GME stay near 1% of days.
WILD_RANGE = 0.50
MAX_WILD_SHARE = 0.03
IMPOSSIBLE_MOVE = 2.0  # log return, a 7x change in one day
PRICE_COLUMNS = ["Open", "High", "Low", "Close", "Adj Close"]


@dataclass(frozen=True)
class RawHistory:
    symbol: str
    bars: pd.DataFrame
    instrument_type: str
    name: str
    currency: str
    exchange: str
    session_end: pd.Timestamp | None


@dataclass(frozen=True)
class PriceHistory:
    """Cleaned bars. `bars` prices are dividend adjusted; `raw_close` is as traded."""

    symbol: str
    name: str
    kind: str
    currency: str
    exchange: str
    days_per_year: int
    bars: pd.DataFrame
    raw_close: pd.Series
    notes: tuple[str, ...]

    @property
    def last_price(self) -> float:
        return float(self.raw_close.iloc[-1])


def fetch_history(symbol: str) -> RawHistory:
    yf.config.debug.hide_exceptions = False
    ticker = yf.Ticker(symbol)
    try:
        bars = ticker.history(period=HISTORY_PERIOD, interval="1d", auto_adjust=False)
        meta = ticker.history_metadata or {}
    except (YFPricesMissingError, YFTickerMissingError) as exc:
        raise SymbolNotFound(f"Yahoo Finance has no price history for {symbol}.") from exc
    except YFRateLimitError as exc:
        raise DataSourceUnavailable(
            "Yahoo Finance is limiting requests right now. Try again in a few minutes."
        ) from exc
    except Exception as exc:
        logger.exception("Yahoo download failed for %s", symbol)
        raise DataSourceUnavailable("Could not reach Yahoo Finance. Try again shortly.") from exc
    if bars.empty:
        raise SymbolNotFound(f"Yahoo Finance has no price history for {symbol}.")

    regular = (meta.get("currentTradingPeriod") or {}).get("regular") or {}
    return RawHistory(
        symbol=symbol,
        bars=bars,
        instrument_type=str(meta.get("instrumentType", "")),
        name=str(meta.get("longName") or meta.get("shortName") or symbol),
        currency=str(meta.get("currency") or ""),
        exchange=str(meta.get("fullExchangeName") or meta.get("exchangeName") or ""),
        session_end=_as_timestamp(regular.get("end"), bars.index.tz),
    )


def _as_timestamp(value: object, tz: tzinfo | None) -> pd.Timestamp | None:
    if value is None:
        return None
    if isinstance(value, int | float):
        return pd.Timestamp(value, unit="s", tz="UTC").tz_convert(tz)
    return pd.Timestamp(value)


def clean_bars(raw: RawHistory, now: datetime | None = None) -> PriceHistory:
    now_ts = pd.Timestamp(now or datetime.now(UTC))
    if raw.instrument_type not in SUPPORTED_TYPES:
        found = raw.instrument_type.lower() or "unknown type"
        raise UnsupportedInstrument(
            f"{raw.symbol} is not supported ({found}). Use a stock, ETF, index or cryptocurrency."
        )
    is_crypto = raw.instrument_type == CRYPTO
    notes: list[str] = []

    bars = _drop_unfinished_bar(raw.bars, raw.session_end, now_ts)
    if len(bars) < len(raw.bars):
        notes.append("Today's session is not finished, so its incomplete bar is left out.")

    bars, dropped = _drop_bad_rows(bars)
    if dropped:
        notes.append(f"{dropped} daily bars with missing prices or no trading were left out.")
    if bars.empty:
        raise UnusableData(f"{raw.symbol} has no usable daily prices.")

    notes.extend(_check_freshness(raw.symbol, bars.index[-1], now_ts))
    adjusted = _adjust_for_dividends(bars)
    if not is_crypto:
        adjusted, assumed = _remove_corporate_actions(adjusted)
        notes.extend(assumed)
    _refuse_corrupt_prices(raw.symbol, adjusted)
    max_gap = CRYPTO_MAX_GAP_DAYS if is_crypto else MARKET_MAX_GAP_DAYS
    adjusted, hole = _after_last_hole(adjusted, max_gap)
    notes.extend(hole)
    jump = CRYPTO_JUMP if is_crypto else MARKET_JUMP
    notes.extend(_check_returns(raw.symbol, adjusted["close"], jump))

    return PriceHistory(
        symbol=raw.symbol,
        name=raw.name,
        kind=SUPPORTED_TYPES[raw.instrument_type],
        currency=raw.currency,
        exchange=raw.exchange,
        days_per_year=CRYPTO_DAYS_PER_YEAR if is_crypto else MARKET_DAYS_PER_YEAR,
        bars=adjusted,
        raw_close=bars.loc[adjusted.index, "Close"].astype(float),
        notes=tuple(notes),
    )


def _drop_unfinished_bar(
    bars: pd.DataFrame, session_end: pd.Timestamp | None, now: pd.Timestamp
) -> pd.DataFrame:
    """Drop the last bar while its session is running; its range and close are partial."""
    last = bars.index[-1]
    if session_end is None:
        same_day = last.date() == now.tz_convert(last.tz).date()
        return bars.iloc[:-1] if same_day else bars
    same_session = last.date() == session_end.tz_convert(last.tz).date()
    if same_session and now < session_end + SETTLE_DELAY:
        return bars.iloc[:-1]
    return bars


def _drop_bad_rows(bars: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    prices = bars[PRICE_COLUMNS]
    valid = np.isfinite(prices).all(axis=1) & (prices > 0).all(axis=1)
    no_trading = (bars["High"] == bars["Low"]) & (bars["Volume"] == 0)
    kept = bars[valid & ~no_trading].sort_index()
    kept = kept[~kept.index.duplicated(keep="last")]
    return kept, len(bars) - len(kept)


def _adjust_for_dividends(bars: pd.DataFrame) -> pd.DataFrame:
    """Scale the whole bar by Yahoo's adjustment so an ex-dividend drop is not a price shock."""
    factor = bars["Adj Close"] / bars["Close"]
    scaled = pd.DataFrame(
        {name.lower(): bars[name] * factor for name in ("Open", "High", "Low", "Close")}
    )
    # Rounding can leave high/low a hair inside open/close.
    return scaled.assign(high=scaled.max(axis=1), low=scaled.min(axis=1))


def _after_last_hole(bars: pd.DataFrame, max_gap: int) -> tuple[pd.DataFrame, list[str]]:
    """A return across a long hole is not a daily return, so start after the last one."""
    days = pd.Series(bars.index.tz_localize(None).normalize())
    holes = np.flatnonzero(days.diff().dt.days.to_numpy() > max_gap)
    if not len(holes):
        return bars, []
    kept = bars.iloc[holes[-1] :]
    first = kept.index[0].date()
    return kept, [
        f"Prices are missing for a stretch before {first}, so only later history is used."
    ]


def _remove_corporate_actions(bars: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Rescale earlier bars so a demerger or missed split is not read as a crash."""
    gaps = np.log(bars["open"] / bars["close"].shift()).fillna(0.0)
    recent_move = np.log(bars["close"]).diff().rolling(CALM_WINDOW, min_periods=2).std().shift()
    calm = recent_move < CALM_DAILY_MOVE
    drops = gaps.where((gaps < CORPORATE_ACTION_GAP) & calm, 0.0)
    found = drops[drops < 0]
    if found.empty:
        return bars, []
    later_drops = drops[::-1].cumsum()[::-1].shift(-1, fill_value=0.0)
    notes = [
        f"The overnight drop of {1 - np.exp(gap):.0%} on {day.date()} is treated as a demerger or "
        "split and left out. If it was a real crash, this forecast is too low."
        for day, gap in found.items()
    ]
    return bars.mul(np.exp(later_drops), axis=0), notes


def _refuse_corrupt_prices(symbol: str, bars: pd.DataFrame) -> None:
    moves = np.log(bars["close"]).diff().abs()
    wild = np.log(bars["high"] / bars["low"]) > WILD_RANGE
    if moves.max() > IMPOSSIBLE_MOVE or wild.mean() > MAX_WILD_SHARE:
        raise UnusableData(
            f"Yahoo's price history for {symbol} contains impossible swings, so a forecast "
            "from it would be wrong."
        )


def _check_freshness(symbol: str, last: pd.Timestamp, now: pd.Timestamp) -> list[str]:
    age = (now.tz_convert(last.tz).date() - last.date()).days
    if age > STALE_LIMIT_DAYS:
        raise UnusableData(
            f"{symbol} last traded on {last.date()}. It looks suspended or delisted, "
            "so a forecast would be meaningless."
        )
    if age > STALE_WARNING_DAYS:
        return [f"The latest price is {age} days old ({last.date()})."]
    return []


def _check_returns(symbol: str, close: pd.Series, jump: float) -> list[str]:
    returns = np.log(close).diff().dropna()
    if returns.empty:
        return []
    unchanged = float((returns.abs() < 1e-9).mean())
    if unchanged > MAX_UNCHANGED_SHARE:
        raise UnusableData(
            f"{symbol} closed unchanged on {unchanged:.0%} of days. Either it trades too rarely "
            "or the source rounds its price, so daily moves cannot be measured."
        )
    recent = returns.iloc[-REPORTED_JUMP_DAYS:]
    jumps = recent[recent.abs() > jump]
    if jumps.empty:
        return []
    dates = ", ".join(str(d.date()) for d in jumps.index[-3:])
    return [
        f"Very large one-day moves on {dates}. They are treated as real. If the source has an "
        "error there, the forecast may be too high."
    ]
