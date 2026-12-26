"""Real downloads. Run with: pytest -m live"""

import pytest

from app.errors import SymbolNotFound, UnsupportedInstrument, UnusableData
from app.services.market_data import clean_bars, fetch_history
from app.services.volatility.engine import build_forecast

pytestmark = pytest.mark.live


@pytest.mark.parametrize("symbol", ["AAPL", "RELIANCE.NS", "^NSEI", "SPY", "BTC-USD", "ETH-USD"])
def test_supported_symbols(symbol: str) -> None:
    result = build_forecast(clean_bars(fetch_history(symbol)))
    for h in result.horizons:
        assert 1 < h.volatility < 300
        outer = h.ranges[1]
        assert outer.tests and outer.hits / outer.tests > 0.88


def test_unknown_symbol() -> None:
    with pytest.raises(SymbolNotFound):
        fetch_history("ZZZZNOPE")


def test_corrupt_history_is_refused() -> None:
    with pytest.raises(UnusableData):
        build_forecast(clean_bars(fetch_history("TON-USD")))


def test_currency_pair_is_refused() -> None:
    with pytest.raises(UnsupportedInstrument):
        clean_bars(fetch_history("EURUSD=X"))
