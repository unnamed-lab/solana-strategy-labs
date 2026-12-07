/**
 * Every figure on screen goes through here, so the whole product agrees on
 * sign, digits and separators. Locale and time zone are pinned: a server render
 * and a client render must produce the same string, or hydration fails.
 */

const LOCALE = "en-GB";

/**
 * Number formatting is written out rather than delegated to `Intl`. Node and
 * Chrome do not ship the same ICU data: en-GB compact notation comes back as
 * "12.4M" on one and "12.4m" on the other, and USD comes back as "US$" in both
 * while the design wants "$". A server render that disagrees with the client
 * fails hydration, so the separators and the currency mark are ours.
 */
function group(whole: string): string {
  return whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

function fixed(value: number, digits: number): string {
  const [whole = "0", fraction] = Math.abs(value).toFixed(digits).split(".");
  const grouped = group(whole);
  return fraction === undefined ? grouped : `${grouped}.${fraction}`;
}

function signed(value: number, digits: number): string {
  return `${value < 0 ? "\u2212" : ""}${fixed(value, digits)}`;
}

const COMPACT_UNITS: ReadonlyArray<{ threshold: number; suffix: string }> = [
  { threshold: 1e12, suffix: "T" },
  { threshold: 1e9, suffix: "B" },
  { threshold: 1e6, suffix: "M" },
  { threshold: 1e3, suffix: "K" },
];

/**
 * Compact notation is written out rather than asked of `Intl`: Node and Chrome
 * disagree on the case of the suffix in en-GB ("M" against "m"), and a server
 * render that disagrees with the client fails hydration.
 */
function compact(value: number): string {
  const abs = Math.abs(value);
  for (const unit of COMPACT_UNITS) {
    if (abs >= unit.threshold) {
      const scaled = value / unit.threshold;
      return `${scaled.toFixed(Math.abs(scaled) >= 100 ? 0 : 1)}${unit.suffix}`;
    }
  }
  return value.toFixed(0);
}

const timestampFormatter = new Intl.DateTimeFormat(LOCALE, {
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
  timeZone: "UTC",
});

const dateFormatter = new Intl.DateTimeFormat(LOCALE, {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

/** A fraction as a percentage, with the sign kept for returns. */
export function formatPercent(fraction: number, digits = 2, signed = true): string {
  const value = fraction * 100;
  const text = `${Math.abs(value).toFixed(digits)}%`;
  if (!signed) return text;
  if (value > 0) return `+${text}`;
  if (value < 0) return `\u2212${text}`;
  return text;
}

/** A value that is already a percentage, such as `max_drawdown_pct`. */
export function formatPercentPoints(value: number, digits = 1): string {
  return `${value.toFixed(digits)}%`;
}

export function formatNumber(value: number, digits = 2): string {
  return signed(value, digits);
}

export function formatRatio(value: number | null, digits = 2): string {
  return value === null ? "n/a" : formatNumber(value, digits);
}

export function formatUsd(value: number): string {
  return `${value < 0 ? "\u2212" : ""}$${fixed(value, 2)}`;
}

export function formatUsdWhole(value: number): string {
  return `${value < 0 ? "\u2212" : ""}$${fixed(value, 0)}`;
}

export function formatSignedUsd(value: number): string {
  if (value === 0) return formatUsd(0);
  const text = `$${fixed(value, 2)}`;
  return value > 0 ? `+${text}` : `\u2212${text}`;
}

export function formatCompactUsd(value: number): string {
  return `$${compact(value)}`;
}

/** A count in base-token units, e.g. "10.9M BONK". */
export function formatCompact(value: number): string {
  return compact(value);
}

/** A rate held as a fraction, shown to four places: 0.0003333 is 0.0333%. */
export function formatRate(fraction: number): string {
  return `${(fraction * 100).toFixed(4)}%`;
}

/** Seconds as a short human duration: "2h 15m", "1d 4h", "45m". */
export function formatDuration(seconds: number): string {
  const total = Math.max(0, Math.round(seconds));
  if (total < 60) return `${total}s`;
  const days = Math.floor(total / 86_400);
  const hours = Math.floor((total % 86_400) / 3_600);
  const minutes = Math.floor((total % 3_600) / 60);
  if (days > 0) return hours > 0 ? `${days}d ${hours}h` : `${days}d`;
  if (hours > 0) return minutes > 0 ? `${hours}h ${minutes}m` : `${hours}h`;
  return `${minutes}m`;
}


export function formatPrice(value: number): string {
  const digits = Math.abs(value) >= 100 ? 2 : Math.abs(value) >= 1 ? 4 : 6;
  return `${value < 0 ? "\u2212" : ""}${fixed(value, digits)}`;
}

/** A number at a caller-chosen precision, grouped the same way as every figure. */
export function formatFixed(value: number, digits: number): string {
  return `${value < 0 ? "\u2212" : ""}${fixed(value, digits)}`;
}

const shortTimestampFormatter = new Intl.DateTimeFormat(LOCALE, {
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
  timeZone: "UTC",
});

export function formatTimestamp(seconds: number): string {
  return `${timestampFormatter.format(new Date(seconds * 1000))} UTC`;
}

export function formatShortTimestamp(seconds: number): string {
  return `${shortTimestampFormatter.format(new Date(seconds * 1000))}`;
}

export function formatDate(seconds: number): string {
  return dateFormatter.format(new Date(seconds * 1000));
}

export function formatLeverage(value: number): string {
  return `${formatNumber(value, value < 10 ? 2 : 1)}\u00d7`;
}

export function shortHash(hash: string, length = 10): string {
  return `${hash.slice(0, length)}\u2026`;
}

export function titleCase(value: string): string {
  return value.charAt(0).toUpperCase() + value.slice(1);
}

/** "outOfSample" and "poolEnded" read as sentences, not as code. */
export function humanise(value: string): string {
  const spaced = value
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .replace(/_/g, " ")
    .toLowerCase();
  return titleCase(spaced);
}

export function formatBars(bars: number): string {
  return `${group(Math.abs(Math.trunc(bars)).toString())} ${bars === 1 ? "bar" : "bars"}`;
}
