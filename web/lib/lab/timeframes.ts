/**
 * The chart's display intervals.
 *
 * A display interval is not an execution interval: the engine always runs on
 * the stored base timeframe, and the chart folds that series on epoch-aligned
 * boundaries, which is the same rule `resample.py` uses. So a 1h candle on
 * screen is the 1h candle the data describes, never a sketch of one.
 *
 * Only intervals the stored series can derive are offered. A calendar week or
 * month is not offered at all: epoch-aligned buckets would start on a Thursday
 * and mislabel a month, and a mislabelled candle is worse than no candle.
 */

export const CHART_TIMEFRAMES = [
  "5m",
  "15m",
  "30m",
  "1h",
  "2h",
  "4h",
  "6h",
  "12h",
  "1d",
] as const;

export type ChartTimeframe = (typeof CHART_TIMEFRAMES)[number];

export const DEFAULT_TIMEFRAME: ChartTimeframe = "15m";

export const CHART_TIMEFRAME_SECONDS: Readonly<Record<ChartTimeframe, number>> = {
  "5m": 300,
  "15m": 900,
  "30m": 1_800,
  "1h": 3_600,
  "2h": 7_200,
  "4h": 14_400,
  "6h": 21_600,
  "12h": 43_200,
  "1d": 86_400,
};

export const CHART_TIMEFRAME_LABEL: Readonly<Record<ChartTimeframe, string>> = {
  "5m": "5m",
  "15m": "15m",
  "30m": "30m",
  "1h": "1h",
  "2h": "2h",
  "4h": "4h",
  "6h": "6h",
  "12h": "12h",
  "1d": "1D",
};

export type TimeframeGroup = "Minutes" | "Hours" | "Days";

export const TIMEFRAME_GROUPS: ReadonlyArray<{
  group: TimeframeGroup;
  items: readonly ChartTimeframe[];
}> = [
  { group: "Minutes", items: ["5m", "15m", "30m"] },
  { group: "Hours", items: ["1h", "2h", "4h", "6h", "12h"] },
  { group: "Days", items: ["1d"] },
];

/**
 * How many candles the chart should show when it lands on a timeframe.
 *
 * Fifteen minutes is the default screen, so it gets the fullest view at 45
 * bars. Coarser intervals taper by a few percent each step rather than falling
 * away: a daily chart at 34 bars still fills the pane, and no timeframe looks
 * sparse. The stored window behind the view is larger, so panning stays cheap.
 */
const TARGET_VISIBLE_BARS: Readonly<Record<ChartTimeframe, number>> = {
  "5m": 46,
  "15m": 45,
  "30m": 44,
  "1h": 42,
  "2h": 41,
  "4h": 40,
  "6h": 38,
  "12h": 36,
  "1d": 34,
};

/** Hard ceiling on a single window, so a thin pool cannot ask for a huge read. */
export const MAX_WINDOW_BARS = 20_000;
const MIN_WINDOW_BARS = 240;
const PAN_ROOM = 1.3;

export function targetVisibleBars(timeframe: ChartTimeframe): number {
  return TARGET_VISIBLE_BARS[timeframe];
}

/** True when `timeframe` can be folded from a series stored at `baseSeconds`. */
export function canDeriveTimeframe(timeframe: ChartTimeframe, baseSeconds: number): boolean {
  const seconds = CHART_TIMEFRAME_SECONDS[timeframe];
  return Number.isFinite(baseSeconds) && baseSeconds > 0 && seconds >= baseSeconds && seconds % baseSeconds === 0;
}

/** The catalogue filtered to what this stored series can honestly produce. */
export function deriveTimeframes(baseSeconds: number): ChartTimeframe[] {
  return CHART_TIMEFRAMES.filter((timeframe) => canDeriveTimeframe(timeframe, baseSeconds));
}

/**
 * Base bars to hold for a timeframe: the visible window plus room to pan, and
 * enough coarse bars that a daily view is not five candles wide.
 */
export function desiredWindowBars(timeframe: ChartTimeframe, baseSeconds: number): number {
  const ratio = Math.max(1, Math.round(CHART_TIMEFRAME_SECONDS[timeframe] / baseSeconds));
  const wanted = Math.ceil(targetVisibleBars(timeframe) * ratio * PAN_ROOM);
  return Math.min(MAX_WINDOW_BARS, Math.max(MIN_WINDOW_BARS, wanted));
}

/** The closest timeframe at or above `baseSeconds`, for a sane initial selection. */
export function initialTimeframe(baseSeconds: number): ChartTimeframe {
  const derivable = deriveTimeframes(baseSeconds);
  return derivable.includes(DEFAULT_TIMEFRAME) ? DEFAULT_TIMEFRAME : (derivable[0] ?? DEFAULT_TIMEFRAME);
}
export function isChartTimeframe(value: string): value is ChartTimeframe {
  return (CHART_TIMEFRAMES as readonly string[]).includes(value);
}

/**
 * Seconds for any interval label the cache or the DSL may use (`1m` to `1d`).
 * A label that cannot be parsed is not guessed at.
 */
export function secondsOfTimeframeLabel(label: string): number | null {
  if (isChartTimeframe(label)) return CHART_TIMEFRAME_SECONDS[label];
  const match = /^(\d+)([mhd])$/.exec(label.trim());
  if (match === null) return null;
  const count = Number(match[1]);
  const unit = match[2];
  const factor = unit === "m" ? 60 : unit === "h" ? 3_600 : 86_400;
  return Number.isFinite(count) && count > 0 ? count * factor : null;
}
