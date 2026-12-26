import { SymbolSearch } from "./symbol-search";

const QUICK = ["AAPL", "NVDA", "SPY", "^GSPC", "RELIANCE.NS", "^NSEI", "BTC-USD", "ETH-USD"];

type Props = { symbol: string; onPick: (symbol: string) => void };

export function QuoteBar({ symbol, onPick }: Props) {
  return (
    <header className="on-board bg-board text-board-text">
      <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 pt-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <p className="text-lg font-semibold text-white">Volatility Desk</p>
        <SymbolSearch symbol={symbol} onPick={onPick} />
      </div>
      <nav aria-label="Common symbols" className="mx-auto max-w-7xl overflow-x-auto px-2 sm:px-4">
        <ul className="flex">
          {QUICK.map((item) => (
            <li key={item}>
              <button
                type="button"
                aria-pressed={item === symbol}
                onClick={() => onPick(item)}
                className="h-11 px-2 whitespace-nowrap hover:text-white aria-pressed:text-amber"
              >
                {item}
              </button>
            </li>
          ))}
        </ul>
      </nav>
    </header>
  );
}
