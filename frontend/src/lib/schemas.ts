import { z } from "zod";

const verdict = z.enum(["better", "worse", "no_clear_difference"]);

const priceRange = z.object({
  level: z.number(),
  low: z.number().positive(),
  high: z.number().positive(),
  hits: z.number().int().nullable(),
  tests: z.number().int().nullable(),
});

const modelRow = z.object({
  model: z.enum(["combined", "ewma", "garch", "gjr", "har", "hist21"]),
  volatility: z.number().nullable(),
  improvement: z.number().nullable(),
  t_stat: z.number().nullable(),
  verdict: verdict.nullable(),
  bias_pct: z.number().nullable(),
  tests: z.number().int().nullable(),
});

const horizon = z.object({
  days: z.number().int().positive(),
  volatility: z.number().positive(),
  benchmark_volatility: z.number(),
  percentile: z.number(),
  ranges: z.array(priceRange).length(2),
  models: z.array(modelRow),
  independent_windows: z.number().int(),
  track: z.array(z.object({ day: z.iso.date(), forecast: z.number(), realised: z.number() })),
});

export const forecastSchema = z.object({
  instrument: z.object({
    symbol: z.string(),
    name: z.string(),
    kind: z.string(),
    currency: z.string(),
    exchange: z.string(),
    days_per_year: z.number().int(),
  }),
  as_of: z.iso.date(),
  last_price: z.number().positive(),
  history_start: z.iso.date(),
  history_days: z.number().int(),
  prices: z.array(z.object({ day: z.iso.date(), close: z.number() })).min(2),
  horizons: z.array(horizon).min(1),
  notes: z.array(z.string()),
});

export const searchSchema = z.object({
  results: z.array(
    z.object({ symbol: z.string(), name: z.string(), kind: z.string(), exchange: z.string() }),
  ),
});

export const errorSchema = z.object({ code: z.string(), message: z.string() });

export type Forecast = z.infer<typeof forecastSchema>;
export type Horizon = Forecast["horizons"][number];
export type PriceRange = Horizon["ranges"][number];
export type ModelRow = Horizon["models"][number];
export type TrackPoint = Horizon["track"][number];
export type SearchHit = z.infer<typeof searchSchema>["results"][number];
