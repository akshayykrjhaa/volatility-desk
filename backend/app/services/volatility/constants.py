"""Fixed choices of the forecasting method. Explained in the README."""

HORIZONS = (1, 5, 10, 21)
LEVELS = (0.80, 0.95)

REFIT_EVERY = 21  # days between parameter re-estimations in the backtest
MIN_TRAIN = 500
MAX_TRAIN = 1260
MIN_BLOCKS = 12  # at least 252 out-of-sample forecasts
MAX_BLOCKS = 48  # at most 1008

EWMA_DECAY = 0.94
EWMA_SEED_DAYS = 60
BENCHMARK_WINDOW = 21
HAR_WEEK = 5
HAR_MONTH = 22

MIN_CALIBRATION = 200
MIN_TESTS = 100

BENCHMARK = "hist21"
COMBINED = "combined"
MEMBERS = ("ewma", "garch", "gjr", "har")
MODELS = (COMBINED, *MEMBERS, BENCHMARK)
