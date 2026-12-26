from collections.abc import Iterator

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import main
from app.api.rate_limit import RateLimiter
from app.errors import DataSourceUnavailable, SymbolNotFound
from app.services import forecasts, market_data
from app.services.cache import TTLCache
from tests.synthetic import raw_history, simulate


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setattr(forecasts, "_forecasts", TTLCache(60))
    monkeypatch.setattr(forecasts, "_searches", TTLCache(60))
    monkeypatch.setattr(main, "limiter", RateLimiter(1000))
    yield TestClient(main.app, raise_server_exceptions=False)


def serve(monkeypatch: pytest.MonkeyPatch, bars: pd.DataFrame) -> list[str]:
    calls: list[str] = []
    shifted = bars.set_axis(
        pd.bdate_range(end=pd.Timestamp.now("America/New_York").normalize(), periods=len(bars))
    )

    def fake(symbol: str) -> market_data.RawHistory:
        calls.append(symbol)
        end = pd.Timestamp("2020-01-01", tz="America/New_York")
        return raw_history(shifted, symbol=symbol, session_end=end)

    monkeypatch.setattr(forecasts, "fetch_history", fake)
    return calls


def test_forecast_is_complete_and_consistent(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    bars = simulate(1800)[0]
    calls = serve(monkeypatch, bars)
    body = client.get("/api/v1/forecast/test").json()
    client.get("/api/v1/forecast/TEST")
    assert calls == ["TEST"]  # second request is cached

    assert body["last_price"] == pytest.approx(bars["Close"].iloc[-1])
    assert [h["days"] for h in body["horizons"]] == [1, 5, 10, 21]
    widths = []
    for h in body["horizons"]:
        inner, outer = h["ranges"]
        assert outer["low"] < inner["low"] < body["last_price"] < inner["high"] < outer["high"]
        assert inner["hits"] / inner["tests"] == pytest.approx(0.80, abs=0.12)
        assert outer["hits"] / outer["tests"] == pytest.approx(0.95, abs=0.07)
        rows = {m["model"]: m for m in h["models"]}
        assert rows["combined"]["volatility"] == pytest.approx(h["volatility"])
        members = [rows[k]["volatility"] ** 2 for k in ("ewma", "garch", "gjr", "har")]
        assert np.sqrt(np.mean(members)) == pytest.approx(h["volatility"])
        widths.append(outer["high"] - outer["low"])
    assert widths == sorted(widths)


def test_track_matches_prices(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    serve(monkeypatch, simulate(1800)[0])
    body = client.get("/api/v1/forecast/TEST").json()
    point = body["horizons"][0]["track"][-1]
    a, b = body["prices"][-2:]
    assert point["day"] == a["day"]  # forecast made at a, settled at b
    move = abs(np.log(b["close"] / a["close"])) * np.sqrt(252) * 100
    assert point["realised"] == pytest.approx(move)


@pytest.mark.parametrize(
    ("error", "status"), [(SymbolNotFound("nope"), 404), (DataSourceUnavailable("down"), 503)]
)
def test_known_errors_reach_the_user(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, error: Exception, status: int
) -> None:
    def fail(_: str) -> None:
        raise error

    monkeypatch.setattr(forecasts, "fetch_history", fail)
    response = client.get("/api/v1/forecast/ABC")
    assert response.status_code == status
    assert response.json()["message"] == str(error)


def test_unexpected_errors_do_not_leak(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(_: str) -> None:
        raise RuntimeError("secret path")

    monkeypatch.setattr(forecasts, "fetch_history", fail)
    response = client.get("/api/v1/forecast/ABC")
    assert response.status_code == 500
    assert "secret" not in response.text


@pytest.mark.parametrize("bad", ["A B", "A;B", "A" * 21, "<x>", ".A"])
def test_rejects_malformed_symbols(client: TestClient, bad: str) -> None:
    assert client.get(f"/api/v1/forecast/{bad}").status_code == 422


def test_search_keeps_supported_types(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeSearch:
        def __init__(self, *_: object, **__: object) -> None:
            self.quotes = [
                {"symbol": "INFY.NS", "quoteType": "EQUITY", "shortname": "Infosys"},
                {"symbol": "EURUSD=X", "quoteType": "CURRENCY"},
            ]

    monkeypatch.setattr(forecasts.yf, "Search", FakeSearch)
    results = client.get("/api/v1/search", params={"q": "inf"}).json()["results"]
    assert [r["symbol"] for r in results] == ["INFY.NS"]


def test_rate_limit(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main, "limiter", RateLimiter(2))
    codes = [client.get("/api/v1/forecast/A;B").status_code for _ in range(3)]
    assert codes == [422, 422, 429]
