import { useEffect, useState } from "react";
import { searchSymbols } from "@/lib/api";
import type { SearchHit } from "@/lib/schemas";

const DEBOUNCE_MS = 250;
export const SEARCHABLE = /^[\p{L}\p{N}_ .&^'-]{1,40}$/u;

type Result = { query: string; hits: SearchHit[]; failed: boolean };

export function useSymbolSearch(text: string) {
  const query = text.trim();
  const active = SEARCHABLE.test(query);
  const [result, setResult] = useState<Result | null>(null);

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      searchSymbols(query, controller.signal)
        .then(({ results }) => setResult({ query, hits: results, failed: false }))
        .catch(() => {
          if (!controller.signal.aborted) setResult({ query, hits: [], failed: true });
        });
    }, DEBOUNCE_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query, active]);

  return active && result?.query === query ? result : null;
}
