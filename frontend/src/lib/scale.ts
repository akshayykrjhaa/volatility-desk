export type Scale = (value: number) => number;

export function linear(domain: [number, number], range: [number, number]): Scale {
  const slope = (range[1] - range[0]) / (domain[1] - domain[0] || 1);
  return (value) => range[0] + (value - domain[0]) * slope;
}

/** Round tick values (1, 2 or 5 times a power of ten) inside [low, high]. */
export function ticks(low: number, high: number, count: number): number[] {
  const raw = (high - low) / count;
  if (!(raw > 0)) return [low];
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * power).find((s) => s >= raw) ?? 10 * power;
  const first = Math.ceil(low / step);
  const last = Math.floor(high / step);
  return Array.from({ length: last - first + 1 }, (_, i) => Number(((first + i) * step).toPrecision(8)));
}

export function linePath(points: ReadonlyArray<readonly [number, number]>): string {
  return points.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`).join("");
}

/** Indices of the first data point in each new month, thinned to at most `max`. */
export function monthStarts(days: string[], max: number): number[] {
  const starts = days.flatMap((day, i) =>
    i > 0 && day.slice(0, 7) !== days[i - 1]?.slice(0, 7) ? [i] : [],
  );
  const every = Math.max(1, Math.ceil(starts.length / max));
  return starts.filter((_, i) => i % every === 0);
}
