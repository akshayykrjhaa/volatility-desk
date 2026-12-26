import numpy as np
import pytest

from app.services.volatility.evaluation import calibrate, hac_t_stat, qlike, score


def test_qlike_is_lowest_at_the_true_variance() -> None:
    realised = np.random.default_rng(0).chisquare(1, 200_000) * 4.0
    losses = {f: qlike(np.full_like(realised, f), realised).mean() for f in (2.0, 4.0, 8.0)}
    assert min(losses, key=losses.get) == 4.0


def test_score_detects_a_better_and_a_worse_model() -> None:
    rng = np.random.default_rng(1)
    true = np.exp(rng.normal(0, 0.7, 1000))
    realised = true * rng.chisquare(1, 1000)
    flat = np.full(1000, realised.mean())
    assert score(true, flat, realised).verdict == "better"
    assert score(flat, true, realised).verdict == "worse"
    assert score(flat * 1.21, flat, realised).bias_pct == pytest.approx(10)


def test_equal_models_are_rarely_called_different() -> None:
    rng = np.random.default_rng(2)
    calls = 0
    for _ in range(400):
        noise = np.convolve(rng.normal(size=1020), np.ones(21), mode="valid")  # overlapping
        t, critical = hac_t_stat(noise)
        calls += abs(t) > critical
    assert calls / 400 < 0.12


def test_score_needs_enough_tests() -> None:
    assert score(np.ones(50), np.ones(50), np.ones(50)) is None


@pytest.mark.parametrize("level", [0.80, 0.95])
def test_ranges_cover_what_they_promise(level: float) -> None:
    rng = np.random.default_rng(3)
    variance = np.exp(rng.normal(-9, 0.5, 3000))
    moves = np.sqrt(variance) * rng.standard_t(4, 3000)
    band = calibrate(variance, np.append(moves[:-1], np.nan), 1, level)
    assert band.hits / band.tests == pytest.approx(level, abs=0.02)


def test_coverage_is_withheld_when_history_is_short() -> None:
    band = calibrate(np.ones(250), np.random.default_rng(4).normal(size=250), 5, 0.95)
    assert band.hits is None and band.multiplier > 1.5
