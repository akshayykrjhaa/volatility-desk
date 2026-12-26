"use client";

import { useState, type PointerEvent } from "react";
import { useWidth } from "@/hooks/use-width";
import { formatDay, formatPercent } from "@/lib/format";
import { linear, linePath, monthStarts, ticks } from "@/lib/scale";
import type { TrackPoint } from "@/lib/schemas";
import { ChartScrubber } from "./chart-scrubber";

const HEIGHT = 280;
const PAD = { top: 12, bottom: 28, right: 48 };
const TABLE_ROWS = 20;

export function TrackChart({ track }: { track: TrackPoint[] }) {
  const { ref, width } = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const max = Math.max(...track.flatMap((p) => [p.forecast, p.realised])) * 1.05;
  const x = linear([0, track.length - 1], [0, width - PAD.right]);
  const y = linear([0, max], [HEIGHT - PAD.bottom, PAD.top]);
  const at = (i: number) => Math.max(0, Math.min(track.length - 1, i));
  const point = hover === null ? undefined : track[at(hover)];
  const hoverX = x(at(hover ?? 0));

  function onMove(event: PointerEvent<SVGSVGElement>) {
    const px = event.clientX - event.currentTarget.getBoundingClientRect().left;
    setHover(at(Math.round((px / (width - PAD.right)) * (track.length - 1))));
  }

  return (
    <figure>
      <figcaption className="mb-2 flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted">
        <span className="flex items-center gap-2">
          <span className="h-0.5 w-5 bg-forecast" /> Forecast at the time
        </span>
        <span className="flex items-center gap-2">
          <span className="h-0.5 w-5 bg-actual" /> What then happened
        </span>
      </figcaption>
      <div ref={ref} className="relative has-focus-visible:outline-2 has-focus-visible:outline-forecast" style={{ height: HEIGHT }}>
        <ChartScrubber
          label="Read past forecasts"
          count={track.length}
          index={hover}
          onChange={setHover}
          describe={(i) => {
            const p = track[i];
            if (!p) return "";
            return `${formatDay(p.day)}, forecast ${formatPercent(p.forecast)}, actual ${formatPercent(p.realised)}`;
          }}
        />
        {width > 0 && (
          <svg
            width={width}
            height={HEIGHT}
            role="img"
            aria-label={`Forecast and actual volatility, ${formatDay(track[0]?.day ?? "")} to ${formatDay(track.at(-1)?.day ?? "")}.`}
            onPointerMove={onMove}
            onPointerLeave={() => setHover(null)}
          >
            {ticks(0, max, 4).map((tick) => (
              <g key={tick}>
                <line x1={0} x2={width - PAD.right} y1={y(tick)} y2={y(tick)} className="stroke-line" />
                <text x={width - PAD.right + 8} y={y(tick) + 4} className="figure fill-muted text-xs">
                  {tick}%
                </text>
              </g>
            ))}
            {monthStarts(track.map((p) => p.day), width < 560 ? 4 : 8).map((i) => (
              <text key={i} x={x(i)} y={HEIGHT - 8} className="fill-muted text-xs">
                {new Date(`${track[i]?.day}T00:00:00Z`).toLocaleDateString("en-GB", {
                  month: "short",
                  year: "2-digit",
                  timeZone: "UTC",
                })}
              </text>
            ))}
            <path
              d={linePath(track.map((p, i) => [x(i), y(p.realised)] as const))}
              className="fill-none stroke-actual"
              strokeWidth={1.25}
              strokeLinejoin="round"
            />
            <path
              d={linePath(track.map((p, i) => [x(i), y(p.forecast)] as const))}
              className="fill-none stroke-forecast"
              strokeWidth={2.25}
              strokeLinejoin="round"
            />
            {point && (
              <g>
                <line x1={hoverX} x2={hoverX} y1={PAD.top} y2={HEIGHT - PAD.bottom} className="stroke-muted" />
                <circle cx={hoverX} cy={y(point.realised)} r={4} className="fill-actual stroke-sheet" strokeWidth={2} />
                <circle cx={hoverX} cy={y(point.forecast)} r={4} className="fill-forecast stroke-sheet" strokeWidth={2} />
              </g>
            )}
          </svg>
        )}
        {point && (
          <div
            className="pointer-events-none absolute top-0 border border-line bg-sheet px-2.5 py-1.5 text-sm whitespace-nowrap"
            style={hoverX > width / 2 ? { right: width - hoverX + 10 } : { left: hoverX + 10 }}
          >
            <p className="text-muted">Forecast made {formatDay(point.day)}</p>
            <p>
              <span className="mr-2 inline-block h-0.5 w-4 bg-forecast align-middle" />
              <strong>{formatPercent(point.forecast)}</strong> forecast
            </p>
            <p>
              <span className="mr-2 inline-block h-0.5 w-4 bg-actual align-middle" />
              <strong>{formatPercent(point.realised)}</strong> actual
            </p>
          </div>
        )}
      </div>
      <details className="mt-2 text-sm">
        <summary className="inline-block cursor-pointer py-2 underline underline-offset-4">
          Show the last {TABLE_ROWS} results as a table
        </summary>
        <table className="mt-1 w-full max-w-md text-right">
          <thead className="text-muted">
            <tr>
              <th className="py-1 text-left font-normal">Forecast made</th>
              <th className="font-normal">Forecast</th>
              <th className="font-normal">Actual</th>
            </tr>
          </thead>
          <tbody>
            {track.slice(-TABLE_ROWS).reverse().map((p) => (
              <tr key={p.day} className="border-t border-line">
                <td className="py-1 text-left">{formatDay(p.day)}</td>
                <td>{formatPercent(p.forecast)}</td>
                <td>{formatPercent(p.realised)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
