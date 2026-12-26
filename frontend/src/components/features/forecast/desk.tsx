"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useForecast } from "@/hooks/use-forecast";
import { formatDay } from "@/lib/format";
import type { Forecast, Horizon } from "@/lib/schemas";
import { Headline } from "./headline";
import { HorizonStrip } from "./horizon-strip";
import { ModelTable } from "./model-table";
import { PriceCone } from "./price-cone";
import { QuoteBar } from "./quote-bar";
import { RangePanel } from "./range-panel";
import { TrackChart } from "./track-chart";

const DEFAULT_SYMBOL = "AAPL";
const DEFAULT_DAYS = 5;
const PERIODS = [1, 5, 10, 21];

export function Desk() {
  const params = useSearchParams();
  const pathname = usePathname();
  const router = useRouter();
  const symbol = (params.get("symbol") || DEFAULT_SYMBOL).toUpperCase();
  const requested = Number(params.get("days"));
  const days = PERIODS.includes(requested) ? requested : DEFAULT_DAYS;
  const { data, loading, error, retry } = useForecast(symbol);
  const horizon = data?.horizons.find((h) => h.days === days) ?? data?.horizons[0];

  function go(next: { symbol?: string; days?: number }) {
    const query = new URLSearchParams({ symbol, days: String(days) });
    if (next.symbol) query.set("symbol", next.symbol);
    if (next.days) query.set("days", String(next.days));
    const url = `${pathname}?${query}`;
    if (next.symbol) router.push(url, { scroll: false });
    else router.replace(url, { scroll: false });
  }

  return (
    <>
      <QuoteBar symbol={symbol} onPick={(next) => go({ symbol: next })} />
      <main className="mx-auto max-w-7xl pb-12 sm:px-6 sm:pt-6">
        <p role="status" className={loading ? "bg-forecast-wash px-4 py-3 sm:px-6" : "sr-only"}>
          {loading && `Fitting the models and replaying past forecasts for ${symbol}. This takes a few seconds.`}
        </p>
        {error && (
          <div role="alert" className="flex flex-wrap items-center justify-between gap-3 bg-alert-wash px-4 py-3 sm:px-6">
            <p className="text-alert">{error}</p>
            <button type="button" onClick={retry} className="h-11 border border-alert px-4 text-alert hover:bg-sheet">
              Try again
            </button>
          </div>
        )}
        {data && horizon && !error && (
          <div aria-busy={loading} className={`bg-sheet ${loading ? "opacity-50" : ""}`}>
            <Sheet forecast={data} horizon={horizon} onSelect={(next) => go({ days: next })} />
          </div>
        )}
        {!data && loading && <div className="h-[70vh] bg-sheet" />}
      </main>
    </>
  );
}

type SheetProps = { forecast: Forecast; horizon: Horizon; onSelect: (days: number) => void };

function Sheet({ forecast, horizon, onSelect }: SheetProps) {
  const oneDay = horizon.days === 1;
  return (
    <>
      <Headline forecast={forecast} horizon={horizon} />
      {forecast.notes.length > 0 && (
        <ul aria-label="About this data" className="space-y-1 border-t border-line px-4 py-3 text-sm sm:px-6">
          {forecast.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      )}
      <HorizonStrip forecast={forecast} selected={horizon.days} onSelect={onSelect} />
      <div className="grid gap-10 px-4 py-6 sm:px-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <section aria-labelledby="path-title">
          <h2 id="path-title" className="mb-2 text-xl font-semibold">
            Where the price could go
          </h2>
          <PriceCone forecast={forecast} selected={horizon.days} />
        </section>
        <RangePanel forecast={forecast} horizon={horizon} />
      </div>
      <section aria-labelledby="track-title" className="border-t border-line px-4 py-8 sm:px-6">
        <h2 id="track-title" className="text-xl font-semibold">
          How past forecasts turned out
        </h2>
        <p className="mt-1 mb-4 max-w-3xl text-pretty text-muted">
          Each forecast used only prices known on its day.{" "}
          {oneDay
            ? "One day's actual volatility is just the size of that day's move, so the orange line jumps around. Look at whether the blue line follows its general level."
            : `The actual line is the volatility over the ${horizon.days} days that followed.`}
        </p>
        <TrackChart track={horizon.track} />
      </section>
      <section aria-labelledby="models-title" className="border-t border-line px-4 py-8 sm:px-6">
        <h2 id="models-title" className="text-xl font-semibold">
          Which models earned their place
        </h2>
        <p className="mt-1 mb-4 max-w-3xl text-pretty text-muted">
          Tested on {horizon.models[0]?.tests ?? 0} past days, or about {horizon.independent_windows}{" "}
          separate {horizon.days}-day periods. A model is called better only when its gain is
          unlikely to be luck (5% test). Overall
          bias shows whether a model ran too high (+) or too low (−) on average; it does not measure
          day-to-day error.
        </p>
        <ModelTable horizon={horizon} />
      </section>
      <footer className="border-t border-line px-4 py-6 text-sm text-muted sm:px-6">
        <p className="max-w-3xl text-pretty">
          Daily prices from Yahoo Finance, {forecast.history_days.toLocaleString("en-US")} days since{" "}
          {formatDay(forecast.history_start)}. Forecasts are estimates and can be wrong, most of all
          around earnings and news. Ranges do not subtract dividends due in the period. This is not investment advice.
        </p>
      </footer>
    </>
  );
}
