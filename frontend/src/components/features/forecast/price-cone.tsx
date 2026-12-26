"use client";

import { useState, type PointerEvent } from "react";
import { useWidth } from "@/hooks/use-width";
import { dayWord, formatDay, formatPrice } from "@/lib/format";
import { linear, linePath, monthStarts, ticks } from "@/lib/scale";
import type { Forecast } from "@/lib/schemas";
import { ChartScrubber } from "./chart-scrubber";

const HEIGHT = 360;
const PAD = { top: 16, bottom: 28, left: 0, right: 76 };

type Props = { forecast: Forecast; selected: number };

export function PriceCone({ forecast, selected }: Props) {
  const { ref, width } = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const { instrument, last_price: last, horizons } = forecast;
  const prices = width < 560 ? forecast.prices.slice(-63) : forecast.prices;
  const today = prices.length - 1;
  const furthest = horizons.at(-1)?.days ?? 0;

  const lows = horizons.map((h) => h.ranges[1]?.low ?? last);
  const highs = horizons.map((h) => h.ranges[1]?.high ?? last);
  const closes = prices.map((p) => p.close);
  const min = Math.min(...lows, ...closes);
  const max = Math.max(...highs, ...closes);
  const margin = (max - min) * 0.05;
  const x = linear([0, today + furthest], [PAD.left, width - PAD.right]);
  const y = linear([min - margin, max + margin], [HEIGHT - PAD.bottom, PAD.top]);

  function band(level: 0 | 1): string {
    const edge = (side: "low" | "high") =>
      horizons.map((h) => [x(today + h.days), y(h.ranges[level]?.[side] ?? last)] as const);
    return `${linePath([[x(today), y(last)], ...edge("high"), ...edge("low").reverse()])}Z`;
  }

  function onMove(event: PointerEvent<SVGSVGElement>) {
    const px = event.clientX - event.currentTarget.getBoundingClientRect().left;
    const index = Math.round(((px - PAD.left) / (width - PAD.left - PAD.right)) * (today + furthest));
    setHover(Math.max(0, Math.min(today, index)));
  }

  const chosen = horizons.find((h) => h.days === selected);
  const outer = chosen?.ranges[1];
  const hovered = hover === null ? undefined : prices[Math.min(hover, today)];
  const hoverX = x(Math.min(hover ?? 0, today));

  return (
    <figure>
      <figcaption className="mb-2 flex flex-wrap items-center gap-x-5 gap-y-1 text-sm text-muted">
        <span className="flex items-center gap-2">
          <span className="h-0.5 w-5 bg-ink" /> Closing price
        </span>
        <span className="flex items-center gap-2">
          <span className="size-3 bg-forecast/45" /> 80% range
        </span>
        <span className="flex items-center gap-2">
          <span className="size-3 bg-forecast/20" /> 95% range
        </span>
      </figcaption>
      <div ref={ref} className="relative has-focus-visible:outline-2 has-focus-visible:outline-forecast" style={{ height: HEIGHT }}>
        <ChartScrubber
          label="Read closing prices"
          count={prices.length}
          index={hover}
          onChange={setHover}
          describe={(i) =>
            prices[i] ? `${formatDay(prices[i].day)}, ${formatPrice(prices[i].close, instrument)}` : ""
          }
        />
        {width > 0 && (
          <svg
            width={width}
            height={HEIGHT}
            role="img"
            aria-label={`Closing prices to ${formatDay(forecast.as_of)} followed by the forecast price range for the next ${furthest} ${dayWord(instrument.kind, furthest)}.`}
            onPointerMove={onMove}
            onPointerLeave={() => setHover(null)}
          >
            {ticks(min - margin, max + margin, 5).map((tick) => (
              <g key={tick}>
                <line x1={0} x2={width - PAD.right} y1={y(tick)} y2={y(tick)} className="stroke-line" />
                <text x={width - PAD.right + 8} y={y(tick) + 4} className="figure fill-muted text-xs">
                  {tick.toLocaleString("en-US", { maximumSignificantDigits: 6 })}
                </text>
              </g>
            ))}
            {monthStarts(prices.map((p) => p.day), 6).map((i) => (
              <text key={i} x={x(i)} y={HEIGHT - 8} className="fill-muted text-xs">
                {new Date(`${prices[i]?.day}T00:00:00Z`).toLocaleDateString("en-GB", {
                  month: "short",
                  timeZone: "UTC",
                })}
              </text>
            ))}
            <path d={band(1)} className="fill-forecast/20" />
            <path d={band(0)} className="fill-forecast/30" />
            <path
              d={linePath(prices.map((p, i) => [x(i), y(p.close)] as const))}
              className="fill-none stroke-ink"
              strokeWidth={2}
              strokeLinejoin="round"
            />
            {outer && (
              <g>
                <line
                  x1={x(today + selected)}
                  x2={x(today + selected)}
                  y1={y(outer.high)}
                  y2={y(outer.low)}
                  className="stroke-forecast"
                  strokeWidth={2}
                />
                {[outer.high, outer.low].map((price, i) => (
                  <text
                    key={i}
                    x={x(today + selected) + (selected === furthest ? 4 : 0)}
                    y={y(price) + (i ? 15 : -6)}
                    textAnchor={selected === furthest ? "end" : "middle"}
                    className="figure fill-ink stroke-sheet text-sm font-semibold"
                    strokeWidth={4}
                    paintOrder="stroke"
                  >
                    {formatPrice(price, instrument)}
                  </text>
                ))}
              </g>
            )}
            {hovered && (
              <g>
                <line x1={hoverX} x2={hoverX} y1={PAD.top} y2={HEIGHT - PAD.bottom} className="stroke-muted" />
                <circle cx={hoverX} cy={y(hovered.close)} r={4} className="fill-ink stroke-sheet" strokeWidth={2} />
              </g>
            )}
          </svg>
        )}
        {hovered && (
          <div
            className="pointer-events-none absolute top-0 border border-line bg-sheet px-2.5 py-1.5 text-sm whitespace-nowrap"
            style={hoverX > width / 2 ? { right: width - hoverX + 10 } : { left: hoverX + 10 }}
          >
            <span className="font-semibold">{formatPrice(hovered.close, instrument)}</span>{" "}
            <span className="text-muted">{formatDay(hovered.day)}</span>
          </div>
        )}
      </div>
    </figure>
  );
}
