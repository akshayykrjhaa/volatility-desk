type Props = {
  label: string;
  count: number;
  index: number | null;
  describe: (index: number) => string;
  onChange: (index: number | null) => void;
};

/** Gives keyboard and screen reader users the same readout the pointer gets. */
export function ChartScrubber({ label, count, index, describe, onChange }: Props) {
  const value = Math.min(index ?? count - 1, count - 1);
  return (
    <input
      type="range"
      className="sr-only"
      aria-label={label}
      aria-valuetext={describe(value)}
      min={0}
      max={count - 1}
      value={value}
      onChange={(event) => onChange(Number(event.target.value))}
      onFocus={() => onChange(value)}
      onBlur={() => onChange(null)}
    />
  );
}
