# Volatility Desk

Forecasts how much a stock, ETF, index or cryptocurrency is likely to move over the next 1, 5, 10 and 21 days, and shows how often the same method was right in the past.

![The desk showing Apple](docs/desk.png)

It answers three questions:

- **How volatile will it be?** A yearly volatility figure for each period.
- **Where could the price end up?** 80% and 95% price ranges, and what they mean for a holding of any size.
- **Can I trust that?** Every forecast is replayed over up to 1,008 past days, and the page shows what was forecast next to what happened.

It does **not** predict whether a price will go up or down.

## Run it

You need Python 3.12 or newer and Node.js 20.9 or newer. There are no API keys.

**1. Backend**

```bash
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.lock -e ".[dev]"
.venv/Scripts/python -m uvicorn app.main:app --no-proxy-headers
```

On macOS or Linux, use `.venv/bin/python`. The lock file was made on Windows, so there run `pip install -e ".[dev]"` instead.

**2. Website** (second terminal)

```bash
cd frontend
npm install
npm run build
npm run start
```

Open <http://localhost:3000>. The first forecast for a symbol takes about 4 to 10 seconds, because the models are fitted 98 times to replay the past. After that it is cached for 15 minutes.

You can link straight to a view: `http://localhost:3000/?symbol=BTC-USD&days=10`. Optional settings are listed in [.env.example](.env.example).

## What it works with

Any **stock, ETF, index or cryptocurrency** on Yahoo Finance, as long as the history is long and clean enough. Search by company name, or type the Yahoo symbol.

| Market | How to write the symbol | Checked with |
|---|---|---|
| US stocks and ETFs | plain ticker | `AAPL` `NVDA` `TSLA` `BRK-B` `SPY` `QQQ` |
| India, NSE | `.NS` | `RELIANCE.NS` `TCS.NS` `M&M.NS` |
| India, BSE | `.BO` | Patchy at the source. Prefer `.NS` |
| UK | `.L` (prices in pence) | `VOD.L` |
| Germany | `.DE` | `SAP.DE` |
| Japan | `.T` | `7203.T` |
| Hong Kong | `.HK` | `0700.HK` |
| Australia | `.AX` | `BHP.AX` |
| Canada | `.TO` | `RY.TO` |
| Indices | starts with `^` | `^GSPC` (S&P 500) `^NSEI` (NIFTY 50) |
| Crypto | ends with `-USD` | `BTC-USD` `ETH-USD` `SOL-USD` `DOGE-USD` |

**It refuses to forecast** when the answer would be misleading, and says why:

- Fewer than 752 usable days of history (about 3 years for stocks, 2 years for crypto), so recent listings do not work.
- Suspended or delisted: no trade in the last 30 days.
- The close did not change on more than 20% of days. `SHIB-USD` fails here because the source rounds its tiny price.
- Corrupt source prices, such as `TON-USD`.
- Currencies, futures, options and mutual funds.

Being listed on Yahoo is no guarantee. Some coins have no usable history there.

## Where the data comes from

There is **no fixed dataset and no pre-trained model**. For each symbol, the app downloads up to 10 years of daily open, high, low, close and volume from [Yahoo Finance](https://finance.yahoo.com), using the open-source [yfinance](https://github.com/ranaroussi/yfinance) library, and fits the models to that symbol alone. Prices are kept only in memory.

yfinance is not affiliated with Yahoo, and Yahoo's data is intended for personal use. Get a licensed data source before using this commercially.

Before any modelling, the data is cleaned:

| Problem | What the app does |
|---|---|
| Today's session is still running | Leaves out today's unfinished bar |
| Missing prices, or bars with no trading | Leaves them out and reports the count |
| Dividends and splits | Uses adjusted prices, so an ex-dividend drop is not counted as a shock |
| Overnight drop of a third or more in a calm stock | Treats it as a demerger or missed split, leaves it out and says so |
| A long hole in the history | Uses only the prices after it |
| Other very large moves | Keeps them and lists the dates |

## How it works

```mermaid
flowchart LR
  A[Yahoo daily prices] --> B[Clean and check]
  B --> C[Fit four models]
  C --> D[Average them]
  D --> E[Replay up to 1,008 past days]
  E --> F[Set price ranges from past misses]
  F --> G[Website]
```

**1. Four models.** Each sees volatility differently.

| Model | Idea |
|---|---|
| EWMA | Recent days count more (RiskMetrics, decay 0.94) |
| GARCH(1,1) | Volatility comes in bursts, then drifts back to a long-run level |
| GJR-GARCH | Like GARCH, but falls raise volatility more than rises |
| HAR | Uses each day's high, low and overnight gap, averaged over a day, a week and a month |

**2. A plain average.** The headline forecast is the average of the four variances. Averaging was fixed in advance rather than picking whichever model scored best, because picking a winner after the fact makes results look better than they are.

**3. An honest replay.** The app steps through the past, refitting every 21 days, and forecasts each day using only prices known by then. Automated tests check this: changing future prices must not change any earlier forecast.

**4. A fair comparison.** Every model is compared with a simple baseline, the volatility of the last 21 days. The score is QLIKE, which still ranks forecasts correctly when daily "actual" volatility is noisy. "Better" appears only when the gain passes a 5% significance test that allows for overlapping periods.

**5. Price ranges from real misses.** The ranges do not assume a bell curve. They use the size of this symbol's own past surprises. The page then reports how often earlier ranges held.

Yearly figures use 252 days for stocks and 365 for crypto.

## How well it does

Measured on 26 December 2026. "Held" is how often the 95% range contained the price, so the target is 95%.

| Symbol | Against the baseline, 5 days | Held, 5 days | Held, 21 days |
|---|---|---|---|
| AAPL | Better | 93% | 92% |
| NVDA | Better | 96% | 97% |
| TSLA | Better | 95% | 96% |
| QQQ | Better | 94% | 93% |
| ^GSPC | Better | 94% | 93% |
| RELIANCE.NS | Better | 93% | 89% |
| TCS.NS | Better | 92% | 88% |
| VOD.L | Better | 95% | 95% |
| 7203.T | Better | 96% | 96% |
| BTC-USD | Better | 95% | 88% |
| SOL-USD | Better | 94% | 87% |
| DOGE-USD | No clear difference | 95% | 95% |

**The 21-day ranges are the weak spot.** For several symbols they held less often than they should. When a range has fallen short by more than 3 points, the page says so in red.

### Limits

- A forecast is an estimate. No model can guarantee a correct one.
- It knows only past prices. It does not know about upcoming earnings, elections or news, and it reacts to a shock after the first day rather than before it.
- Ranges do not subtract dividends due in the period.
- About 1,000 past days hold only 47 separate 21-day periods, so long-period results are less certain.
- The combined forecast tends to run somewhat high. The model table shows by how much for each symbol.
- A real crash in a calm stock can be mistaken for a demerger. The page states the assumption whenever it makes one.

This is not investment advice.

## Should you train a model for this later?

**Not yet.** The app already "trains" in the useful sense, since it refits its models to each symbol. A neural network trained on one symbol's 2,500 daily rows would most likely memorise noise. On daily data, simple models like HAR and GARCH are hard to beat.

It becomes worthwhile when you have information these models do not. In order of likely payoff:

1. **Better inputs.** Option-implied volatility (such as VIX or India VIX), earnings dates, and 5-minute prices. These would probably help more than any change of model.
2. **Many symbols together.** Train one model on hundreds of stocks, so it learns from hundreds of thousands of rows instead of 2,500.
3. **Then a gradient-boosted model** such as LightGBM. Have it predict the *correction* to the current combined forecast, not volatility from scratch, so it starts from something that already works.
4. **Deep learning last**, and only with intraday data at scale.

Adopt a trained model only if it passes the same replay used here:

- It is tested only on dates after its training data, with a gap at least as long as the forecast period.
- It beats the **combined forecast**, not just the baseline, on most symbols and in both calm and turbulent years.
- Its price ranges hold at least as often.
- The final test period is used once. Trying many models on it and keeping the best is the most common way to fool yourself.

You would also need point-in-time data that includes delisted companies. Training only on today's survivors makes risk look lower than it is.

## Tests

```bash
# from backend/
.venv/Scripts/python -m pytest            # offline tests
.venv/Scripts/python -m pytest -m live    # real downloads from Yahoo
.venv/Scripts/python -m ruff check .

# from frontend/ (the browser tests need Google Chrome)
npm run typecheck
npm run lint
npm run build && npm run test:e2e
```

The offline tests include a simulated market whose true volatility is known, a comparison of the GARCH forecasts with the `arch` library, and the look-ahead check described above.

## Project layout

```
backend/app/
  api/                    routes and request limit
  services/market_data.py download and cleaning
  services/volatility/    models, replay, scoring, ranges
  schemas/                response format
frontend/src/
  components/features/forecast/   the page
  hooks/, lib/                    data loading, formatting, chart maths
```

API: `GET /api/v1/forecast/{symbol}` and `GET /api/v1/search?q=`. Interactive docs are at <http://localhost:8000/docs>.

**Before hosting it publicly:** the request limit is shared by all visitors, because the backend sees only the website's address. Put a per-visitor limit at your proxy or host.

## Methods

- J.P. Morgan (1996), *RiskMetrics Technical Document*: EWMA
- Bollerslev (1986): GARCH
- Glosten, Jagannathan and Runkle (1993): GJR-GARCH
- Corsi (2009): HAR
- Garman and Klass (1980): volatility from high and low prices
- Patton (2011): why QLIKE suits noisy volatility measures
- Diebold and Mariano (1995), Kiefer and Vogelsang (2005): the significance test
- Vovk, Gammerman and Shafer (2005): conformal prediction, the basis of the price ranges
