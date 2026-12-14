import type { ChartCandle } from "@/lib/lab/candles";

import {
  adx,
  atr,
  bollinger,
  donchian,
  ema,
  macd,
  returnsSeries,
  rsi,
  sma,
  stochastic,
  volumeSma,
  vwap,
  type Series,
} from "./series";

/**
 * The drawable half of the registry in
 * `backend/src/strategy_lab/strategy/registry/core.py`. Names, parameters,
 * outputs and warm-up are the engine's; only placement and formatting are ours.
 *
 * `ema_cross` is registered by the engine but is a state, not a line, so it is
 * reported as not drawable rather than flattened into something it is not.
 */

export const INDICATOR_NAMES = [
  "sma",
  "ema",
  "rsi",
  "atr",
  "bbands",
  "donchian",
  "macd",
  "stoch",
  "adx",
  "volSma",
  "vwap",
  "returns",
  "bollinger_pos",
  "volume_spike",
  "ema_slope",
  "ema_cross",
] as const;

export type IndicatorName = (typeof INDICATOR_NAMES)[number];

export type IndicatorPane = "price" | "volume" | "oscillator" | "legend";

export type ValueFormat = "price" | "plain" | "percent" | "percentPoints" | "ratio" | "volume";

export interface OutputSpec {
  key: string;
  style: "line" | "histogram";
  dashed?: boolean;
  width?: 1 | 2 | 3;
  /** Appended to the legend label, e.g. "upper" for a band. */
  suffix?: string;
}

export interface ParamSpec {
  name: string;
  integer: boolean;
  minimum: number;
  maximum: number;
  step: number;
  fallback: number;
}

export interface IndicatorMeta {
  name: IndicatorName;
  displayName: string;
  pane: IndicatorPane;
  outputs: OutputSpec[];
  params: ParamSpec[];
  format: ValueFormat;
  scale?: { minimum: number; maximum: number };
  drawable: boolean;
  unavailableReason?: string;
}

const PERIOD: ParamSpec = { name: "period", integer: true, minimum: 1, maximum: 1_000, step: 1, fallback: 14 };
const FAST: ParamSpec = { name: "fast", integer: true, minimum: 1, maximum: 1_000, step: 1, fallback: 12 };
const SLOW: ParamSpec = { name: "slow", integer: true, minimum: 1, maximum: 1_000, step: 1, fallback: 26 };
const SIGNAL: ParamSpec = { name: "signal", integer: true, minimum: 1, maximum: 1_000, step: 1, fallback: 9 };
const DEVIATIONS: ParamSpec = {
  name: "deviations",
  integer: false,
  minimum: 0.1,
  maximum: 10,
  step: 0.1,
  fallback: 2,
};
const SMOOTHING: ParamSpec = { name: "smoothing", integer: true, minimum: 1, maximum: 1_000, step: 1, fallback: 3 };

export const INDICATOR_META: Readonly<Record<IndicatorName, IndicatorMeta>> = {
  sma: {
    name: "sma",
    displayName: "SMA",
    pane: "price",
    outputs: [{ key: "value", style: "line" }],
    params: [PERIOD],
    format: "price",
    drawable: true,
  },
  ema: {
    name: "ema",
    displayName: "EMA",
    pane: "price",
    outputs: [{ key: "value", style: "line" }],
    params: [PERIOD],
    format: "price",
    drawable: true,
  },
  rsi: {
    name: "rsi",
    displayName: "RSI",
    pane: "oscillator",
    outputs: [{ key: "value", style: "line" }],
    params: [PERIOD],
    format: "plain",
    scale: { minimum: 0, maximum: 100 },
    drawable: true,
  },
  atr: {
    name: "atr",
    displayName: "ATR",
    // A stop distance, not a line a trader plots. Its value stays in the legend
    // so the reader can see what the stop was measured against.
    pane: "legend",
    outputs: [{ key: "value", style: "line" }],
    params: [PERIOD],
    format: "price",
    drawable: true,
  },
  bbands: {
    name: "bbands",
    displayName: "BB",
    pane: "price",
    outputs: [
      { key: "upper", style: "line", suffix: "upper" },
      { key: "middle", style: "line", dashed: true, suffix: "mid" },
      { key: "lower", style: "line", suffix: "lower" },
    ],
    params: [PERIOD, DEVIATIONS],
    format: "price",
    drawable: true,
  },
  donchian: {
    name: "donchian",
    displayName: "Donchian",
    pane: "price",
    outputs: [
      { key: "upper", style: "line", suffix: "upper" },
      { key: "lower", style: "line", suffix: "lower" },
    ],
    params: [PERIOD],
    format: "price",
    drawable: true,
  },
  macd: {
    name: "macd",
    displayName: "MACD",
    pane: "oscillator",
    outputs: [
      { key: "line", style: "line", suffix: "line" },
      { key: "signal", style: "line", dashed: true, suffix: "signal" },
      { key: "histogram", style: "histogram", suffix: "hist" },
    ],
    params: [FAST, SLOW, SIGNAL],
    format: "plain",
    drawable: true,
  },
  stoch: {
    name: "stoch",
    displayName: "Stochastic",
    pane: "oscillator",
    outputs: [
      { key: "k", style: "line", suffix: "%K" },
      { key: "d", style: "line", dashed: true, suffix: "%D" },
    ],
    params: [PERIOD, SMOOTHING],
    format: "plain",
    scale: { minimum: 0, maximum: 100 },
    drawable: true,
  },
  adx: {
    name: "adx",
    displayName: "ADX",
    pane: "oscillator",
    outputs: [
      { key: "adx", style: "line", width: 2 },
      { key: "plus_di", style: "line", dashed: true, suffix: "+DI" },
      { key: "minus_di", style: "line", dashed: true, suffix: "-DI" },
    ],
    params: [PERIOD],
    format: "plain",
    scale: { minimum: 0, maximum: 100 },
    drawable: true,
  },
  volSma: {
    name: "volSma",
    displayName: "Vol SMA",
    pane: "volume",
    outputs: [{ key: "value", style: "line" }],
    params: [PERIOD],
    format: "volume",
    drawable: true,
  },
  vwap: {
    name: "vwap",
    displayName: "VWAP",
    pane: "price",
    outputs: [{ key: "value", style: "line" }],
    params: [PERIOD],
    format: "price",
    drawable: true,
  },
  returns: {
    name: "returns",
    displayName: "Return",
    pane: "oscillator",
    outputs: [{ key: "value", style: "line" }],
    params: [{ ...PERIOD, fallback: 1 }],
    format: "percent",
    drawable: true,
  },
  bollinger_pos: {
    name: "bollinger_pos",
    displayName: "BB position",
    pane: "oscillator",
    outputs: [{ key: "pos", style: "line" }],
    params: [PERIOD, DEVIATIONS],
    format: "plain",
    scale: { minimum: 0, maximum: 1 },
    drawable: true,
  },
  volume_spike: {
    name: "volume_spike",
    displayName: "Volume spike",
    pane: "oscillator",
    outputs: [{ key: "ratio", style: "line" }],
    params: [PERIOD],
    format: "ratio",
    drawable: true,
  },
  ema_slope: {
    name: "ema_slope",
    displayName: "EMA slope",
    pane: "oscillator",
    outputs: [{ key: "pct", style: "line" }],
    params: [PERIOD],
    format: "percentPoints",
    drawable: true,
  },
  ema_cross: {
    name: "ema_cross",
    displayName: "EMA pair state",
    pane: "oscillator",
    outputs: [{ key: "state", style: "line" }],
    params: [FAST, SLOW],
    format: "plain",
    drawable: false,
    unavailableReason: "The engine's EMA pair state is a ternary signal, not a line, so it is not drawn.",
  },
};

/** Indicators a reader can add as a study, in menu order. */
export const STUDY_INDICATORS: readonly IndicatorName[] = [
  "ema",
  "sma",
  "bbands",
  "donchian",
  "rsi",
  "macd",
  "stoch",
  "adx",
  "atr",
  "volSma",
  "vwap",
  "returns",
  "bollinger_pos",
  "volume_spike",
  "ema_slope",
];

export function isIndicatorName(value: string): value is IndicatorName {
  return (INDICATOR_NAMES as readonly string[]).includes(value);
}

export type IndicatorParams = Record<string, number>;

/** Fill missing parameters with the registry defaults, clamped to their bounds. */
export function resolveParams(name: IndicatorName, input: Record<string, unknown>): IndicatorParams {
  const resolved: IndicatorParams = {};
  for (const spec of INDICATOR_META[name].params) {
    const raw = input[spec.name];
    const numeric = typeof raw === "number" && Number.isFinite(raw) ? raw : spec.fallback;
    const clamped = Math.min(spec.maximum, Math.max(spec.minimum, numeric));
    resolved[spec.name] = spec.integer ? Math.round(clamped) : clamped;
  }
  return resolved;
}

function closesOf(bars: readonly ChartCandle[]): number[] {
  return bars.map((bar) => bar.c);
}

function highsOf(bars: readonly ChartCandle[]): number[] {
  return bars.map((bar) => bar.h);
}

function lowsOf(bars: readonly ChartCandle[]): number[] {
  return bars.map((bar) => bar.l);
}

function volumesOf(bars: readonly ChartCandle[]): number[] {
  return bars.map((bar) => bar.v);
}

/** Compute one indicator over a bar series, keyed by the engine's output names. */
export function computeIndicator(
  name: IndicatorName,
  bars: readonly ChartCandle[],
  params: IndicatorParams,
): Record<string, Series> {
  switch (name) {
    case "sma":
      return { value: sma(closesOf(bars), params.period ?? 20) };
    case "ema":
      return { value: ema(closesOf(bars), params.period ?? 20) };
    case "rsi":
      return { value: rsi(closesOf(bars), params.period ?? 14) };
    case "atr":
      return { value: atr(highsOf(bars), lowsOf(bars), closesOf(bars), params.period ?? 14) };
    case "bbands": {
      const bands = bollinger(closesOf(bars), params.period ?? 20, params.deviations ?? 2);
      return { upper: bands.upper, middle: bands.middle, lower: bands.lower };
    }
    case "donchian": {
      const channel = donchian(highsOf(bars), lowsOf(bars), params.period ?? 20);
      return { upper: channel.upper, lower: channel.lower };
    }
    case "macd": {
      const values = macd(closesOf(bars), params.fast ?? 12, params.slow ?? 26, params.signal ?? 9);
      return { line: values.line, signal: values.signal, histogram: values.histogram };
    }
    case "stoch": {
      const values = stochastic(
        highsOf(bars),
        lowsOf(bars),
        closesOf(bars),
        params.period ?? 14,
        params.smoothing ?? 3,
      );
      return { k: values.k, d: values.d };
    }
    case "adx": {
      const values = adx(highsOf(bars), lowsOf(bars), closesOf(bars), params.period ?? 14);
      return { adx: values.adx, plus_di: values.plusDi, minus_di: values.minusDi };
    }
    case "volSma":
      return { value: volumeSma(volumesOf(bars), params.period ?? 20) };
    case "vwap":
      return {
        value: vwap(
          highsOf(bars),
          lowsOf(bars),
          closesOf(bars),
          volumesOf(bars),
          params.period ?? 20,
        ),
      };
    case "returns":
      return { value: returnsSeries(closesOf(bars), params.period ?? 1) };
    case "bollinger_pos": {
      const values = bollinger(closesOf(bars), params.period ?? 20, params.deviations ?? 2);
      const position: Series = closesOf(bars).map((close, index) => {
        const upper = values.upper[index];
        const lower = values.lower[index];
        if (upper === null || upper === undefined || lower === null || lower === undefined) return null;
        const width = upper - lower;
        return width === 0 ? 0.5 : (close - lower) / width;
      });
      return { pos: position };
    }
    case "volume_spike": {
      const volumes = volumesOf(bars);
      const average = volumeSma(volumes, params.period ?? 20);
      const ratio: Series = volumes.map((value, index) => {
        const mean = average[index];
        if (mean === null || mean === undefined || mean === 0) return null;
        return value / mean;
      });
      return { ratio };
    }
    case "ema_slope": {
      const values = ema(closesOf(bars), params.period ?? 20);
      const slope: Series = values.map((value, index) => {
        if (index === 0) return null;
        const previous = values[index - 1];
        if (value === null || value === undefined || previous === null || previous === undefined || previous === 0) {
          return null;
        }
        return ((value - previous) / previous) * 100;
      });
      return { pct: slope };
    }
    case "ema_cross": {
      const closes = closesOf(bars);
      const fast = ema(closes, params.fast ?? 12);
      const slow = ema(closes, params.slow ?? 26);
      const state: Series = fast.map((fastValue, index) => {
        const slowValue = slow[index];
        if (fastValue === null || fastValue === undefined || slowValue === null || slowValue === undefined) {
          return null;
        }
        return fastValue > slowValue ? 1 : fastValue < slowValue ? -1 : 0;
      });
      return { state };
    }
  }
}
