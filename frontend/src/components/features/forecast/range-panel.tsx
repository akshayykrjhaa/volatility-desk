"use client";

import { useId, useState } from "react";
import { formatMoney, formatPrice, formatSigned, majorCurrency } from "@/lib/format";
import type { Forecast, Horizon, PriceRange } from "@/lib/schemas";

// A range that held this much less often than promised is called out.
const SHORTFALL = 0.03;
const MAX_POSITION = 1e12;
// Plain digits, or comma groups in either the 1,000,000 or the 10,00,000 style.
const AMOUNT = /^(\d{1,3}(,\d{2,3})*,\d{3}|\d+)(\.\d+)?$/;

type Props = { forecast: Forecast; horizon: Horizon };

export function RangePanel({ forecast, horizon }: Props) {
  const id = useId();
  const [text, setText] = useState("10,000");
  const { instrument, last_price: last } = forecast;
  const amount = Number(text.replaceAll(",", ""));
  const valid = AMOUNT.test(text.trim()) && amount > 0 && amount <= MAX_POSITION;

  return (
    <section aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`} className="text-xl font-semibold">
        What that means for a holding
      </h2>
      <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1">
        <label htmlFor={id}>Holding worth</label>
        <input
          id={id}
          inputMode="decimal"
          value={text}
          onChange={(event) => setText(event.target.value)}
          aria-invalid={!valid}
          aria-describedby={valid ? undefined : `${id}-error`}
          className="h-11 w-36 border border-muted bg-sheet px-3 text-right text-base aria-invalid:border-alert"
        />
        <span className="text-muted">{majorCurrency(instrument)}</span>
      </div>
      {!valid && (
        <p id={`${id}-error`} className="mt-1 text-alert">
          Enter an amount above zero, such as 10,000.
        </p>
      )}
      <div className="mt-4 divide-y divide-line border-y border-line">
        {horizon.ranges.map((range) => (
          <div key={range.level} className="py-3">
            <p className="flex flex-wrap items-baseline justify-between gap-x-4">
              <span>{Math.round(range.level * 100)}% range</span>
              <span className="figure text-lg font-semibold">
                {formatPrice(range.low, instrument)} to {formatPrice(range.high, instrument)}
              </span>
            </p>
            <p className="mt-0.5 flex flex-wrap items-baseline justify-between gap-x-4 text-muted">
              <span>Change in value</span>
              <span className="figure">
                {[range.low, range.high]
                  .map((price) => price / last - 1)
                  .map((move) =>
                    valid
                      ? `${move < 0 ? "\u2212" : "+"}${formatMoney(Math.abs(move * amount), instrument)}`
                      : formatSigned(move * 100, 1, "%"),
                  )
                  .join(" to ")}
              </span>
            </p>
            <Coverage range={range} />
          </div>
        ))}
      </div>
      <p className="mt-3 text-sm text-muted">
        The range says how far the price may move, not which way. Losses can be larger than the
        range shows.
      </p>
    </section>
  );
}

function Coverage({ range }: { range: PriceRange }) {
  if (range.hits === null || !range.tests) {
    return <p className="mt-1 text-sm text-muted">Not enough history to test this range.</p>;
  }
  const held = range.hits / range.tests;
  const short = held < range.level - SHORTFALL;
  return (
    <p className={`mt-1 text-sm ${short ? "font-medium text-alert" : "text-muted"}`}>
      Held {(held * 100).toFixed(0)}% of the time in {range.tests} past tests
      {short && ". That is less than it should, so allow for a wider move"}.
    </p>
  );
}
