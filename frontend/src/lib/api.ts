import type { z } from "zod";
import { errorSchema, forecastSchema, searchSchema } from "@/lib/schemas";

export class ApiError extends Error {}

async function get<S extends z.ZodType>(
  path: string,
  schema: S,
  signal: AbortSignal,
): Promise<z.infer<S>> {
  let response: Response;
  let body: unknown;
  try {
    response = await fetch(path, { signal });
    body = await response.json();
  } catch (error) {
    if (signal.aborted) throw error;
    throw new ApiError("The forecasting service is not responding. Check that it is running.");
  }
  if (!response.ok) {
    const known = errorSchema.safeParse(body);
    throw new ApiError(known.success ? known.data.message : "The forecast could not be loaded.");
  }
  const parsed = schema.safeParse(body);
  if (!parsed.success) throw new ApiError("The service sent a forecast this page cannot read.");
  return parsed.data;
}

export function fetchForecast(symbol: string, signal: AbortSignal) {
  return get(`/api/v1/forecast/${encodeURIComponent(symbol)}`, forecastSchema, signal);
}

export function searchSymbols(query: string, signal: AbortSignal) {
  return get(`/api/v1/search?q=${encodeURIComponent(query)}`, searchSchema, signal);
}
