import numpy as np
import pandas as pd
import pytest

from app.errors import UnsupportedInstrument, UnusableData
from app.services.market_data import clean_bars
from tests.synthetic import raw_history, simulate

AFTER_CLOSE = pd.Timestamp("2026-12-24 18:00", tz="America/New_York")


@pytest.fixture
def bars() -> pd.DataFrame:
    return simulate(300)[0]


def test_drops_the_bar_of_a_running_session(bars: pd.DataFrame) -> None:
    during = pd.Timestamp("2026-12-24 12:00", tz="America/New_York")
    history = clean_bars(raw_history(bars), during)
    assert len(history.bars) == 299
    assert "not finished" in history.notes[0]


def test_keeps_the_bar_once_the_session_has_settled(bars: pd.DataFrame) -> None:
    history = clean_bars(raw_history(bars), AFTER_CLOSE)
    assert len(history.bars) == 300
    assert history.notes == ()


def test_keeps_the_last_bar_when_the_reported_session_is_the_next_one(bars: pd.DataFrame) -> None:
    next_end = pd.Timestamp("2026-12-28 16:00", tz="America/New_York")
    assert len(clean_bars(raw_history(bars, session_end=next_end), AFTER_CLOSE).bars) == 300


def test_dividend_does_not_look_like_a_price_move(bars: pd.DataFrame) -> None:
    paid = bars.copy()
    paid.iloc[150:, :4] *= 0.9  # 10% dividend on day 150
    paid["Adj Close"] = np.where(np.arange(300) < 150, paid["Close"] * 0.9, paid["Close"])
    before = np.diff(np.log(clean_bars(raw_history(bars), AFTER_CLOSE).bars["close"]))
    after = np.diff(np.log(clean_bars(raw_history(paid), AFTER_CLOSE).bars["close"]))
    np.testing.assert_allclose(after, before, atol=1e-12)


def test_last_price_is_the_traded_price(bars: pd.DataFrame) -> None:
    changed = bars.assign(**{"Adj Close": bars["Close"] * 0.5})
    history = clean_bars(raw_history(changed), AFTER_CLOSE)
    assert history.last_price == pytest.approx(bars["Close"].iloc[-1])


def test_removes_missing_and_untraded_bars(bars: pd.DataFrame) -> None:
    broken = bars.copy()
    broken.iloc[10, 3] = np.nan
    broken.iloc[20, :5] = broken.iloc[20, 3]
    broken.iloc[20, 5] = 0
    history = clean_bars(raw_history(broken), AFTER_CLOSE)
    assert len(history.bars) == 298
    assert history.notes[0].startswith("2 daily bars")


@pytest.mark.parametrize("kind", ["CURRENCY", "FUTURE", "MUTUALFUND", ""])
def test_refuses_unsupported_instruments(bars: pd.DataFrame, kind: str) -> None:
    with pytest.raises(UnsupportedInstrument):
        clean_bars(raw_history(bars, instrument_type=kind), AFTER_CLOSE)


def test_refuses_a_delisted_symbol(bars: pd.DataFrame) -> None:
    with pytest.raises(UnusableData, match="delisted"):
        clean_bars(raw_history(bars), AFTER_CLOSE + pd.Timedelta(days=60))


def test_refuses_a_symbol_that_barely_trades(bars: pd.DataFrame) -> None:
    stale = bars.copy()
    stale.iloc[100:200, :5] = 50.0
    with pytest.raises(UnusableData, match="too rarely"):
        clean_bars(raw_history(stale), AFTER_CLOSE)


def test_demergers_are_left_out_and_reported(bars: pd.DataFrame) -> None:
    split = bars.copy()
    split.iloc[100:, :5] /= 2
    split.iloc[200:, :5] /= 3
    history = clean_bars(raw_history(split), AFTER_CLOSE)
    clean = clean_bars(raw_history(bars), AFTER_CLOSE)
    moves = np.diff(np.log(history.bars["close"]))
    expected = np.diff(np.log(clean.bars["close"]))
    # The gap is replaced by "no overnight move"; simulated bars open at the prior close.
    np.testing.assert_allclose(moves, expected, atol=1e-9)
    assert len(history.notes) == 2 and "real crash" in history.notes[0]
    assert history.last_price == pytest.approx(split["Close"].iloc[-1])


def test_a_crash_in_an_already_wild_stock_is_kept(bars: pd.DataFrame) -> None:
    wild = bars.copy()
    wild.iloc[180:200:2, :5] *= 1.4
    wild.iloc[200:, :5] *= 0.6
    history = clean_bars(raw_history(wild), AFTER_CLOSE)
    assert not any("demerger" in n for n in history.notes)
    assert np.diff(np.log(history.bars["close"])).min() < -0.45


def test_large_rises_are_kept_and_reported(bars: pd.DataFrame) -> None:
    jumped = bars.copy()
    jumped.iloc[200:, :5] *= 1.8
    history = clean_bars(raw_history(jumped), AFTER_CLOSE)
    assert np.diff(np.log(history.bars["close"])).max() > 0.5
    assert "treated as real" in history.notes[0]


def test_crypto_crashes_are_kept(bars: pd.DataFrame) -> None:
    crashed = bars.copy()
    crashed.iloc[200:, :5] *= 0.6
    history = clean_bars(raw_history(crashed, instrument_type="CRYPTOCURRENCY"), AFTER_CLOSE)
    assert np.diff(np.log(history.bars["close"])).min() < -0.4


def test_refuses_corrupt_prices(bars: pd.DataFrame) -> None:
    corrupt = bars.copy()
    corrupt.iloc[::20, 1] *= 5
    with pytest.raises(UnusableData, match="impossible"):
        clean_bars(raw_history(corrupt), AFTER_CLOSE)
    spike = bars.copy()
    spike.iloc[150, :5] *= 200
    with pytest.raises(UnusableData, match="impossible"):
        clean_bars(raw_history(spike), AFTER_CLOSE)


def test_history_restarts_after_a_long_hole(bars: pd.DataFrame) -> None:
    holed = bars.drop(bars.index[100:120])
    history = clean_bars(raw_history(holed), AFTER_CLOSE)
    assert len(history.bars) == 180
    assert "only later history" in history.notes[0]


def test_crypto_uses_a_365_day_year(bars: pd.DataFrame) -> None:
    history = clean_bars(raw_history(bars, instrument_type="CRYPTOCURRENCY"), AFTER_CLOSE)
    assert history.days_per_year == 365
