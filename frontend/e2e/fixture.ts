import type { Page } from "@playwright/test";
import type { Forecast, Horizon } from "../src/lib/schemas";

function day(offset: number): string {
  return new Date(Date.UTC(2026, 11, 24 + offset)).toISOString().slice(0, 10);
}

function horizon(days: number, volatility: number): Horizon {
  const width = 0.02 * Math.sqrt(days);
  const names = ["combined", "ewma", "garch", "gjr", "har", "hist21"] as const;
  return {
    days,
    volatility,
    benchmark_volatility: 20,
    percentile: 50,
    ranges: [
      { level: 0.8, low: 100 * (1 - width), high: 100 * (1 + width), hits: 640, tests: 800 },
      { level: 0.95, low: 100 * (1 - 2 * width), high: 100 * (1 + 2 * width), hits: 700, tests: 800 },
    ],
    models: names.map((model) => ({
      model,
      volatility,
      improvement: model === "hist21" ? null : 0.1,
      t_stat: model === "hist21" ? null : 3,
      verdict: model === "hist21" ? null : "better",
      bias_pct: 1,
      tests: 1000,
    })),
    independent_windows: Math.floor(1000 / days),
    track: Array.from({ length: 60 }, (_, i) => ({ day: day(i - 90), forecast: 20, realised: 18 })),
  };
}

export function forecast(symbol: string, change: Partial<Forecast["instrument"]> = {}): Forecast {
  return {
    instrument: {
      symbol,
      name: `${symbol} Company`,
      kind: "Stock",
      currency: "USD",
      exchange: "NYSE",
      days_per_year: 252,
      ...change,
    },
    as_of: day(0),
    last_price: 100,
    history_start: "2016-12-27",
    history_days: 2513,
    prices: Array.from({ length: 126 }, (_, i) => ({ day: day(i - 125), close: 95 + (i % 7) })),
    horizons: [horizon(1, 21), horizon(5, 22), horizon(10, 23), horizon(21, 24)],
    notes: [],
  };
}

export async function serveForecasts(page: Page, change: Partial<Forecast["instrument"]> = {}) {
  await page.route("**/api/v1/forecast/*", (route) => {
    const symbol = decodeURIComponent(route.request().url().split("/").pop() ?? "");
    return route.fulfill({ json: forecast(symbol, change) });
  });
}
