import { useEffect, useState } from "react";
import { ApiError, fetchForecast } from "@/lib/api";
import type { Forecast } from "@/lib/schemas";

type Settled = { key: string; error: string | null };

/** Keeps the previous forecast on screen while the next one loads. */
export function useForecast(symbol: string) {
  const [attempt, setAttempt] = useState(0);
  const [data, setData] = useState<Forecast | null>(null);
  const [settled, setSettled] = useState<Settled | null>(null);
  const key = `${symbol}#${attempt}`;

  useEffect(() => {
    const controller = new AbortController();
    fetchForecast(symbol, controller.signal)
      .then((forecast) => {
        setData(forecast);
        setSettled({ key, error: null });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const message = error instanceof ApiError ? error.message : "Something went wrong.";
        setSettled({ key, error: message });
      });
    return () => controller.abort();
  }, [symbol, key]);

  const loading = settled?.key !== key;
  const error = loading ? null : settled.error;
  return { data, loading, error, retry: () => setAttempt((n) => n + 1) };
}
