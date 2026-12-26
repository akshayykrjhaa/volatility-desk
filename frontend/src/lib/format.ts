import type { Forecast } from "@/lib/schemas";

type Instrument = Forecast["instrument"];

// Some exchanges quote in hundredths of the currency. Yahoo marks those with these codes.
const MINOR_UNITS: Record<string, { suffix: string; major: string }> = {
  GBp: { suffix: "p", major: "GBP" },
  ZAc: { suffix: "c", major: "ZAR" },
  ILA: { suffix: " ag", major: "ILS" },
};

const LOCALES: Record<string, string> = { INR: "en-IN" };

function priceDigits(value: number): Intl.NumberFormatOptions {
  const size = Math.abs(value);
  if (size >= 0.1) {
    const digits = size < 1.1 ? 4 : 2; // stablecoins and penny shares need the extra places
    return { minimumFractionDigits: digits, maximumFractionDigits: digits };
  }
  return { minimumSignificantDigits: 2, maximumSignificantDigits: 4 };
}

function currencyFormat(code: string, options: Intl.NumberFormatOptions): Intl.NumberFormat {
  try {
    return new Intl.NumberFormat(LOCALES[code] ?? "en-US", {
      style: "currency",
      currency: code,
      ...options,
    });
  } catch {
    return new Intl.NumberFormat("en-US", options);
  }
}

export function formatPrice(value: number, instrument: Instrument): string {
  const plain = new Intl.NumberFormat("en-US", priceDigits(value));
  if (instrument.kind === "Index") return plain.format(value);
  const minor = MINOR_UNITS[instrument.currency];
  if (minor) return `${plain.format(value)}${minor.suffix}`;
  return currencyFormat(instrument.currency, priceDigits(value)).format(value);
}

export function majorCurrency(instrument: Instrument): string {
  return MINOR_UNITS[instrument.currency]?.major ?? instrument.currency;
}

export function formatMoney(value: number, instrument: Instrument): string {
  const options = { maximumFractionDigits: 0 };
  return currencyFormat(majorCurrency(instrument), options).format(value);
}

export function formatPercent(value: number, digits = 1): string {
  return `${value.toFixed(digits)}%`;
}

export function formatSigned(value: number, digits: number, suffix = ""): string {
  const text = Math.abs(value).toFixed(digits);
  if (Number(text) === 0) return `${text}${suffix}`;
  return `${value > 0 ? "+" : "\u2212"}${text}${suffix}`;
}

export function formatDay(iso: string, withYear = true): string {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    ...(withYear && { year: "numeric" }),
    timeZone: "UTC",
  });
}

export function dayWord(kind: string, days: number): string {
  const unit = days === 1 ? "day" : "days";
  return kind === "Crypto" ? unit : `trading ${unit}`;
}
