import { formatPercent, formatSigned } from "@/lib/format";
import type { Horizon, ModelRow } from "@/lib/schemas";

const MODELS: Record<ModelRow["model"], { name: string; about: string }> = {
  combined: { name: "Combined", about: "Average of the four below. This is the forecast shown above" },
  ewma: { name: "EWMA", about: "Recent days count more than older ones" },
  garch: { name: "GARCH", about: "Volatility drifts back to its long-run level" },
  gjr: { name: "GJR-GARCH", about: "Same, but falls raise volatility more than rises" },
  har: { name: "HAR", about: "Uses each day's high and low over a day, week and month" },
  hist21: { name: "Last 21 days", about: "The simple baseline the others must beat" },
};

const VERDICTS = {
  better: "Better",
  worse: "Worse",
  no_clear_difference: "No clear difference",
} as const;

export function ModelTable({ horizon }: { horizon: Horizon }) {
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Model comparison">
      <table className="w-full min-w-xl text-right">
        <thead className="border-b border-ink text-sm text-muted">
          <tr>
            <th className="py-2 pl-2 text-left font-normal">Model</th>
            <th className="px-3 font-normal">Forecast now</th>
            <th className="px-3 font-normal">Overall bias</th>
            <th className="px-3 font-normal">Gain over baseline</th>
            <th className="pl-3 text-left font-normal">Against baseline</th>
          </tr>
        </thead>
        <tbody>
          {horizon.models.map((row) => (
            <tr key={row.model} className={`border-b border-line ${row.model === "combined" ? "bg-forecast-wash" : ""}`}>
              <th scope="row" className="py-2.5 pl-2 text-left font-normal">
                <span className="font-semibold">{MODELS[row.model].name}</span>
                <span className="hidden text-sm text-muted sm:block">{MODELS[row.model].about}</span>
              </th>
              <td className="px-3 font-semibold">
                {row.volatility === null ? "Did not fit" : formatPercent(row.volatility)}
              </td>
              <td className="px-3">{row.bias_pct === null ? "n/a" : formatSigned(row.bias_pct, 1, "%")}</td>
              <td className="px-3">
                {row.improvement === null ? "" : formatSigned(row.improvement, 3)}
              </td>
              <td className={`pl-3 text-left ${row.verdict === "worse" ? "font-medium text-alert" : ""}`}>
                {row.verdict === null ? "" : VERDICTS[row.verdict]}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
