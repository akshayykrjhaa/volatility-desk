import { dayWord, formatPercent, formatPrice } from "@/lib/format";
import type { Forecast } from "@/lib/schemas";

type Props = { forecast: Forecast; selected: number; onSelect: (days: number) => void };

/** Laid out like an option chain: one column per expiry. Picking one drives the page. */
export function HorizonStrip({ forecast, selected, onSelect }: Props) {
  const { instrument, horizons } = forecast;
  return (
    <div
      role="group"
      aria-label="Forecast period"
      className="grid grid-cols-2 border-y border-line lg:grid-cols-4"
    >
      {horizons.map((h, i) => {
        const outer = h.ranges[1];
        return (
          <button
            key={h.days}
            type="button"
            aria-pressed={h.days === selected}
            onClick={() => onSelect(h.days)}
            className={`group border-line px-4 py-3 text-left hover:bg-desk aria-pressed:bg-forecast aria-pressed:text-white sm:px-6 ${i % 2 ? "border-l" : "lg:border-l"} ${i === 0 ? "lg:border-l-0" : ""} ${i > 1 ? "border-t lg:border-t-0" : ""}`}
          >
            <span className="block text-sm">
              Next {h.days === 1 ? "" : `${h.days} `}
              {dayWord(instrument.kind, h.days)}
            </span>
            <span className="figure block text-3xl font-semibold">
              {formatPercent(h.volatility)}
            </span>
            {outer && (
              <span className="figure block text-sm text-muted group-aria-pressed:text-white">
                {formatPrice(outer.low, instrument)} to {formatPrice(outer.high, instrument)}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
