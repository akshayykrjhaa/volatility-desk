import { dayWord, formatDay, formatPercent, formatPrice } from "@/lib/format";
import type { Forecast, Horizon } from "@/lib/schemas";

function level(percentile: number): string {
  if (percentile >= 80) return "high";
  if (percentile <= 20) return "low";
  return "normal";
}

function standing(percentile: number): string {
  const rounded = Math.round(percentile);
  if (rounded === 0) return "about the lowest of its past forecasts";
  if (rounded === 100) return "about the highest of its past forecasts";
  return `higher than ${rounded}% of its past forecasts`;
}

export function Headline({ forecast, horizon }: { forecast: Forecast; horizon: Horizon }) {
  const { instrument } = forecast;
  const daily = horizon.volatility / Math.sqrt(instrument.days_per_year);
  const own = horizon.percentile;
  return (
    <div className="flex flex-wrap items-end justify-between gap-x-10 gap-y-5 px-4 py-6 sm:px-6">
      <div>
        <h1 className="text-2xl font-semibold text-balance sm:text-3xl">{instrument.name}</h1>
        <p className="mt-1 text-muted">
          {[instrument.symbol, instrument.kind, instrument.exchange].filter(Boolean).join(", ")}
        </p>
        <p className="mt-3">
          <span className="figure text-2xl font-semibold">
            {formatPrice(forecast.last_price, instrument)}
          </span>{" "}
          <span className="text-muted">at the close on {formatDay(forecast.as_of)}</span>
        </p>
      </div>
      <div className="flex max-w-xl flex-col gap-4 sm:flex-row sm:items-end sm:gap-5">
        <p className="figure text-7xl leading-[0.85] font-semibold text-forecast sm:text-8xl">
          {formatPercent(horizon.volatility)}
        </p>
        <p className="text-pretty">
          yearly volatility expected over the next {horizon.days === 1 ? "" : `${horizon.days} `}
          {dayWord(instrument.kind, horizon.days)}. On about two days in three, the move
          should stay under <strong>{formatPercent(daily)}</strong>. That is {level(own)} for{" "}
          {instrument.symbol}: {standing(own)}.
        </p>
      </div>
    </div>
  );
}
