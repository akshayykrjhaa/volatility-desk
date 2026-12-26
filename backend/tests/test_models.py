import numpy as np
import pandas as pd
import pytest
from arch import arch_model

from app.errors import UnusableData
from app.services.volatility.backtest import walk_forward
from app.services.volatility.constants import COMBINED, HORIZONS, MODELS
from app.services.volatility.estimators import (
    forward_sum,
    log_returns,
    range_variance,
    trailing_mean,
)
from app.services.volatility.models import (
    GarchParams,
    ewma_variance,
    fit_garch,
    garch_variance,
    hist_variance,
)
from tests.synthetic import simulate


@pytest.fixture(scope="module")
def market() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    bars, true = simulate(2000)
    lower = bars.rename(columns=str.lower)
    return log_returns(lower), range_variance(lower), true[1:]


def test_forward_sum_and_trailing_mean_by_hand() -> None:
    x = np.array([1.0, 2.0, 3.0, 4.0])
    np.testing.assert_array_equal(forward_sum(x, 2), [5.0, 7.0, np.nan, np.nan])
    np.testing.assert_array_equal(trailing_mean(x, 2), [np.nan, 1.5, 2.5, 3.5])
    assert np.isnan(forward_sum(x, 4)).all()


def test_garman_klass_by_hand() -> None:
    bars = pd.DataFrame(
        {"open": [100, 101], "high": [102, 104], "low": [99, 100], "close": [100, 103]}
    )
    gap = np.log(101 / 100) ** 2
    intraday = 0.5 * np.log(104 / 100) ** 2 - (2 * np.log(2) - 1) * np.log(103 / 101) ** 2
    assert range_variance(bars)[0] == pytest.approx(gap + intraday)


def test_constant_moves_give_that_volatility() -> None:
    returns = np.tile([0.01, -0.01], 100)
    np.testing.assert_allclose(hist_variance(returns)[-1], 1e-4 * np.array(HORIZONS))
    np.testing.assert_allclose(ewma_variance(returns)[-1], 1e-4 * np.array(HORIZONS))


@pytest.mark.parametrize("asymmetric", [False, True])
def test_garch_matches_the_arch_library(market: tuple, asymmetric: bool) -> None:
    returns = market[0][:1000]
    params = fit_garch(returns, asymmetric)
    assert params is not None
    ours = garch_variance(returns, params, 999, 1000)[-1]
    model = arch_model(
        returns * 100, mean="Zero", vol="GARCH", p=1, o=int(asymmetric), q=1, dist="t",
        rescale=False,
    )
    daily = model.fit(disp="off").forecast(horizon=21, reindex=False).variance.to_numpy()[-1]
    theirs = np.array([daily[:h].sum() for h in HORIZONS]) / 100**2
    np.testing.assert_allclose(ours, theirs, rtol=1e-4)


def test_long_horizon_garch_moves_towards_the_long_run_level() -> None:
    params = GarchParams(omega=1e-6, alpha=0.05, gamma=0.0, beta=0.90)
    long_run = 1e-6 / 0.05
    returns = np.append(np.full(500, np.sqrt(long_run)), 0.10)
    total = garch_variance(returns, params, 500, 500)[0]
    per_day = total / np.array(HORIZONS)
    assert (np.diff(per_day) < 0).all() and per_day[-1] > long_run


def test_forecasts_track_the_true_variance(market: tuple) -> None:
    returns, rv, true = market
    run = walk_forward(returns, rv)
    for j, h in enumerate(HORIZONS):
        target = forward_sum(true, h)[run.origins]
        ok = np.isfinite(target)
        ratio = run.variance[COMBINED][ok, j] / target[ok]
        assert abs(np.sqrt(ratio.mean()) - 1) < 0.10
        assert np.corrcoef(run.variance[COMBINED][ok, j], target[ok])[0, 1] > 0.7


def test_past_forecasts_do_not_change_when_the_future_does(market: tuple) -> None:
    """The guard against look-ahead: rewrite the last 60 days and compare everything before."""
    returns, rv, _ = market
    cut = len(returns) - 60
    shocked = np.concatenate([returns[:cut], returns[cut:] * 5])
    shocked_rv = np.concatenate([rv[:cut], rv[cut:] * 25])
    a, b = walk_forward(returns, rv), walk_forward(shocked, shocked_rv)
    before = a.origins < cut
    for name in MODELS:
        np.testing.assert_array_equal(a.variance[name][before], b.variance[name][before])
    assert (a.variance[COMBINED][-1] != b.variance[COMBINED][-1]).all()


def test_live_forecast_equals_the_same_origin_seen_later(market: tuple) -> None:
    """What the app shows today is what the backtest later scores for today."""
    returns, rv, _ = market
    today = walk_forward(returns[:-21], rv[:-21])
    later = walk_forward(returns, rv)
    row = np.flatnonzero(later.origins == today.origins[-1])[0]
    for name in MODELS:
        np.testing.assert_allclose(today.variance[name][-1], later.variance[name][row], rtol=1e-9)


def test_refuses_short_histories(market: tuple) -> None:
    with pytest.raises(UnusableData, match="Only 400 days"):
        walk_forward(market[0][:400], market[1][:400])


def test_failed_fits_are_counted_and_left_out(
    market: tuple, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "app.services.volatility.backtest.fit_all", lambda trains, asymmetric: [None] * len(trains)
    )
    run = walk_forward(market[0], market[1])
    assert run.failed_fits == 2 * 49
    assert np.isnan(run.variance["garch"]).all()
    assert np.isfinite(run.variance[COMBINED]).all()
