"use client";

import { useId, useState, type KeyboardEvent } from "react";
import { SEARCHABLE, useSymbolSearch } from "@/hooks/use-symbol-search";
import { searchSymbols } from "@/lib/api";
import type { SearchHit } from "@/lib/schemas";

type Props = { symbol: string; onPick: (symbol: string) => void };

const SYMBOL = /^[A-Za-z0-9^][A-Za-z0-9.^=&-]{0,19}$/;
const EXPLICIT = /[.^=-]/; // RELIANCE.NS, ^NSEI, BTC-USD: a symbol, not a name

/** An exact symbol wins, then the closest match, then whatever was typed. */
function choose(typed: string, hits: SearchHit[]): string | null {
  const exact = hits.find((hit) => hit.symbol.toLowerCase() === typed.toLowerCase());
  if (exact) return exact.symbol;
  if (hits[0] && !(EXPLICIT.test(typed) && SYMBOL.test(typed))) return hits[0].symbol;
  return SYMBOL.test(typed) ? typed : null;
}

export function SymbolSearch({ symbol, onPick }: Props) {
  const id = useId();
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [submitting, setSubmitting] = useState(false);
  const result = useSymbolSearch(text);
  const typed = text.trim();
  const hits = result?.hits ?? [];
  const showList = open && hits.length > 0;

  let message = "";
  if (open && typed && !SEARCHABLE.test(typed)) message = "Use letters, numbers and . & ^ - only.";
  else if (open && result?.failed)
    message = "Search is unavailable. Type the exact Yahoo symbol and press Load.";
  else if (open && result && hits.length === 0)
    message = "No stock, ETF, index or cryptocurrency matches.";

  function pick(next: string) {
    onPick(next.toUpperCase());
    setText("");
    setOpen(false);
    setActive(-1);
  }

  async function submit() {
    const highlighted = hits[active];
    if (highlighted) return pick(highlighted.symbol);
    if (!SEARCHABLE.test(typed)) return typed && SYMBOL.test(typed) ? pick(typed) : setOpen(true);
    let found = hits;
    if (!result) {
      setSubmitting(true);
      try {
        found = (await searchSymbols(typed, new AbortController().signal)).results;
      } catch {
        found = []; // fall back to the typed symbol; the forecast request reports any problem
      }
      setSubmitting(false);
    }
    const chosen = choose(typed, found);
    if (chosen) pick(chosen);
    else setOpen(true);
  }

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      setOpen(true);
      const step = event.key === "ArrowDown" ? 1 : -1;
      setActive((i) => Math.max(-1, Math.min(hits.length - 1, i + step)));
    } else if (event.key === "Escape") {
      setOpen(false);
      setActive(-1);
    }
  }

  return (
    <form
      className="relative w-full sm:w-96"
      role="search"
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
    >
      <label htmlFor={id} className="sr-only">
        Find a stock, ETF, index or cryptocurrency
      </label>
      <div className="flex border border-board-line focus-within:border-amber">
        <input
          id={id}
          type="text"
          role="combobox"
          aria-expanded={showList}
          aria-controls={showList ? `${id}-list` : undefined}
          aria-activedescendant={showList && active >= 0 ? `${id}-${active}` : undefined}
          aria-autocomplete="list"
          autoComplete="off"
          spellCheck={false}
          readOnly={submitting}
          maxLength={40}
          placeholder={`${symbol}, or search a name`}
          className="h-11 min-w-0 flex-1 bg-transparent px-3 text-base text-amber outline-none placeholder:text-board-text/70"
          value={text}
          onChange={(event) => {
            setText(event.target.value);
            setOpen(true);
            setActive(-1);
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={onKeyDown}
        />
        <button
          type="submit"
          disabled={submitting}
          className="h-11 bg-amber px-4 font-semibold text-board hover:bg-[#ffc658]"
        >
          {submitting ? "Finding" : "Load"}
        </button>
      </div>
      {showList && (
        <ul
          id={`${id}-list`}
          role="listbox"
          aria-label="Matching symbols"
          className="absolute inset-x-0 top-full z-20 border border-t-0 border-board-line bg-board"
        >
          {hits.map((hit, i) => (
            <li key={hit.symbol} id={`${id}-${i}`} role="option" aria-selected={i === active}>
              <button
                type="button"
                tabIndex={-1}
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => pick(hit.symbol)}
                className={`grid w-full grid-cols-[7.5rem_1fr_auto] gap-3 px-3 py-2.5 text-left hover:bg-board-line ${i === active ? "bg-board-line" : ""}`}
              >
                <span className="truncate font-semibold text-amber">{hit.symbol}</span>
                <span className="truncate text-board-text">{hit.name}</span>
                <span className="text-sm text-board-text/80">{hit.exchange || hit.kind}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      <p
        role="status"
        className={
          message
            ? "absolute inset-x-0 top-full z-20 border border-t-0 border-board-line bg-board px-3 py-2.5"
            : "sr-only"
        }
      >
        {message || (showList ? `${hits.length} matches. Use the arrow keys to choose.` : "")}
      </p>
    </form>
  );
}
