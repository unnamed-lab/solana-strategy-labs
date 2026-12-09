import type { Condition, Strategy, Timeframe } from "@/lib/contract";
import { aggregateChartCandles, type ChartCandle } from "@/lib/lab/candles";
import { secondsOfTimeframeLabel } from "@/lib/lab/timeframes";

import {
  INDICATOR_META,
  computeIndicator,
  resolveParams,
  type IndicatorMeta,
  type IndicatorName,
  type IndicatorParams,
  type ValueFormat,
} from "./catalogue";

/**
 * Which indicators the chart may draw, and where their values come from.
 *
 * Strategy indicators are read out of the selected strategy document, so the
 * chart can only show an indicator the run actually evaluated. Studies are the
 * reader's own overlays and are labelled as such everywhere they appear.
 */

const OVERLAY_COLORS = ["#c8a6ff", "#f4c25a", "#7fb0ff", "#ff9db1", "#7fe0c4", "#e0d27f"];
const OSCILLATOR_COLORS = ["#c8a6ff", "#f4c25a", "#7fb0ff", "#ff9db1", "#7fe0c4"];
const STUDY_COLORS = ["#9f8cff", "#f0a860", "#6fd0e0", "#e58ac0", "#a8d96b"];

export interface IndicatorRequest {
  id: string;
  name: IndicatorName;
  /** Any interval label the DSL or the chart may use. */
  timeframe: string;
  params: IndicatorParams;
  source: "strategy" | "study";
  /** Where the strategy used it: entry, exit, stop. Studies say "study". */
  role: string;
  /** Human label including parameters, e.g. "EMA 20". */
  label: string;
}

export interface ChartValuePoint {
  /** Bucket start: where the value is drawn on the time scale. */
  ts: number;
  /** The time the value became knowable: the close of its own bucket. */
  endTs: number;
  value: number;
}

export interface ChartLine {
  id: string;
  label: string;
  color: string;
  style: "line" | "histogram";
  dashed: boolean;
  width: 1 | 2 | 3;
  points: Array<{ time: number; value: number }>;
  history: ChartValuePoint[];
  last: number | null;
}

export interface IndicatorGroup {
  id: string;
  label: string;
  pane: IndicatorMeta["pane"];
  format: ValueFormat;
  scale?: { minimum: number; maximum: number };
  source: "strategy" | "study";
  meta: IndicatorMeta;
  lines: ChartLine[];
  unavailable: string | null;
}

function formatParams(name: IndicatorName, params: IndicatorParams): string {
  switch (name) {
    case "macd":
      return `${params.fast ?? 12} ${params.slow ?? 26} ${params.signal ?? 9}`;
    case "bbands":
    case "bollinger_pos":
      return `${params.period ?? 20} ${(params.deviations ?? 2).toFixed(1)}`;
    case "stoch":
      return `${params.period ?? 14} ${params.smoothing ?? 3}`;
    case "ema_cross":
      return `${params.fast ?? 12} ${params.slow ?? 26}`;
    default:
      return String(params.period ?? 14);
  }
}

export function indicatorLabel(name: IndicatorName, params: IndicatorParams): string {
  return `${INDICATOR_META[name].displayName} ${formatParams(name, params)}`.trim();
}

function refParams(ref: {
  period?: number | null;
  fast?: number | null;
  slow?: number | null;
  signal?: number | null;
  deviations?: number | null;
  smoothing?: number | null;
}): Record<string, number> {
  const out: Record<string, number> = {};
  if (ref.period !== null && ref.period !== undefined) out.period = ref.period;
  if (ref.fast !== null && ref.fast !== undefined) out.fast = ref.fast;
  if (ref.slow !== null && ref.slow !== undefined) out.slow = ref.slow;
  if (ref.signal !== null && ref.signal !== undefined) out.signal = ref.signal;
  if (ref.deviations !== null && ref.deviations !== undefined) out.deviations = ref.deviations;
  if (ref.smoothing !== null && ref.smoothing !== undefined) out.smoothing = ref.smoothing;
  return out;
}

/**
 * Walk a condition tree and collect every indicator operand. A price field is
 * not an indicator and is skipped; a numeric literal is not one either.
 */
function walkCondition(
  condition: Condition | null | undefined,
  emit: (name: IndicatorName, tf: Timeframe | null | undefined, params: Record<string, number>) => void,
): void {
  if (condition === null || condition === undefined) return;
  for (const key of ["all", "any"] as const) {
    const members = condition[key];
    if (members !== null && members !== undefined) {
      for (const member of members) walkCondition(member, emit);
    }
  }
  if (condition.not !== null && condition.not !== undefined) walkCondition(condition.not, emit);

  const left = condition.left;
  if (left !== null && left !== undefined && "ind" in left) {
    emit(left.ind as IndicatorName, left.tf, refParams(left));
  }
  for (const operand of [condition.right, condition.upper]) {
    if (operand !== null && operand !== undefined && typeof operand === "object" && "ind" in operand) {
      emit(operand.ind as IndicatorName, operand.tf, refParams(operand));
    }
  }
}

function push(
  out: IndicatorRequest[],
  seen: Set<string>,
  strategy: Strategy,
  name: string,
  tf: Timeframe | null | undefined,
  params: Record<string, unknown>,
  role: string,
): void {
  if (!(name in INDICATOR_META)) return;
  const indicator = name as IndicatorName;
  const timeframe = tf ?? strategy.baseTimeframe;
  const resolved = resolveParams(indicator, params);
  const id = `${indicator}|${timeframe}|${JSON.stringify(resolved)}`;
  if (seen.has(id)) return;
  seen.add(id);
  out.push({
    id,
    name: indicator,
    timeframe,
    params: resolved,
    source: "strategy",
    role,
    label: indicatorLabel(indicator, resolved),
  });
}

/** Every indicator the strategy evaluates, with the timeframe and parameters it used. */
export function extractStrategyIndicators(strategy: Strategy): IndicatorRequest[] {
  const out: IndicatorRequest[] = [];
  const seen = new Set<string>();
  const emit = (role: string) => (name: IndicatorName, tf: Timeframe | null | undefined, params: Record<string, number>) =>
    push(out, seen, strategy, name, tf, params, role);

  walkCondition(strategy.entry, emit("entry"));
  walkCondition(strategy.shortEntry, emit("entry"));
  walkCondition(strategy.exit, emit("exit"));

  const stops = strategy.stops;
  if (stops !== null && stops !== undefined) {
    for (const key of ["stopLoss", "trailing"] as const) {
      const stop = stops[key];
      if (stop === null || stop === undefined) continue;
      if (stop.type === "atr") {
        push(
          out,
          seen,
          strategy,
          "atr",
          stop.tf,
          { period: stop.period },
          key === "stopLoss" ? "stop" : "trailing",
        );
      }
    }
  }

  return out;
}

function colourFor(source: "strategy" | "study", pane: IndicatorMeta["pane"], index: number): string {
  const palette = source === "study" ? STUDY_COLORS : pane === "price" ? OVERLAY_COLORS : OSCILLATOR_COLORS;
  return palette[index % palette.length] as string;
}

interface BucketCache {
  get(seconds: number): ChartCandle[];
}

function bucketCacheFor(base: readonly ChartCandle[]): BucketCache {
  const cache = new Map<number, ChartCandle[]>();
  return {
    get(seconds: number): ChartCandle[] {
      const cached = cache.get(seconds);
      if (cached !== undefined) return cached;
      const bars = aggregateChartCandles(base, seconds);
      cache.set(seconds, bars);
      return bars;
    },
  };
}

function lastAtOrBefore(history: readonly ChartValuePoint[], at: number): number | null {
  let low = 0;
  let high = history.length - 1;
  let found: ChartValuePoint | null = null;
  while (low <= high) {
    const middle = (low + high) >> 1;
    const entry = history[middle] as ChartValuePoint;
    if (entry.endTs <= at) {
      found = entry;
      low = middle + 1;
    } else {
      high = middle - 1;
    }
  }
  return found === null ? null : found.value;
}

/**
 * Build the drawable groups for the chart.
 *
 * Every value on a display candle is the last value whose own bucket had closed
 * by that candle's close, which is the engine's rule for a coarser operand. No
 * value is ever read from a bucket that was still forming.
 */
export function buildIndicatorGroups(args: {
  base: readonly ChartCandle[];
  display: readonly ChartCandle[];
  displaySeconds: number;
  baseSeconds: number;
  requests: readonly IndicatorRequest[];
  studies: readonly IndicatorRequest[];
}): IndicatorGroup[] {
  const { base, display, displaySeconds, baseSeconds, requests, studies } = args;
  if (display.length === 0) return [];

  const buckets = bucketCacheFor(base);
  const groups: IndicatorGroup[] = [];

  const render = (request: IndicatorRequest, index: number) => {
    const meta = INDICATOR_META[request.name];
    const groupId = `${request.source}:${request.id}`;
    const colour = colourFor(request.source, meta.pane, index);

    if (!meta.drawable) {
      groups.push({
        id: groupId,
        label: request.label,
        pane: meta.pane,
        format: meta.format,
        scale: meta.scale,
        source: request.source,
        meta,
        lines: [],
        unavailable: meta.unavailableReason ?? "This indicator has no drawable series.",
      });
      return;
    }

    const indicatorSeconds = secondsOfTimeframeLabel(request.timeframe) ?? 0;
    if (indicatorSeconds === 0 || indicatorSeconds < baseSeconds || indicatorSeconds % baseSeconds !== 0) {
      groups.push({
        id: groupId,
        label: `${request.label} · ${request.timeframe}`,
        pane: meta.pane,
        format: meta.format,
        scale: meta.scale,
        source: request.source,
        meta,
        lines: [],
        unavailable: `No ${request.timeframe} bars are stored, so this cannot be drawn without inventing a series.`,
      });
      return;
    }

    const bars = indicatorSeconds === baseSeconds ? [...base] : buckets.get(indicatorSeconds);
    const outputs = computeIndicator(request.name, bars, request.params);

    const lines: ChartLine[] = [];
    for (const [outputIndex, output] of meta.outputs.entries()) {
      const series = outputs[output.key];
      if (series === undefined) continue;

      const history: ChartValuePoint[] = [];
      for (let cursor = 0; cursor < bars.length; cursor += 1) {
        const value = series[cursor];
        if (value === null || value === undefined || !Number.isFinite(value)) continue;
        const bucketStart = (bars[cursor] as ChartCandle).ts;
        history.push({ ts: bucketStart, endTs: bucketStart + indicatorSeconds, value });
      }

      // A value is drawn on its own bucket, and only once that bucket closed by
      // the last displayed candle's close. Nothing from a forming bucket is ever
      // plotted, and a 1h operand stays a smooth 1h line rather than a staircase.
      const lastClose = (display[display.length - 1] as ChartCandle).ts + displaySeconds;
      const points: Array<{ time: number; value: number }> = [];
      for (const entry of history) {
        if (entry.endTs > lastClose) continue;
        points.push({ time: entry.ts, value: entry.value });
      }

      const last = history.length === 0 ? null : (history[history.length - 1] as ChartValuePoint).value;
      lines.push({
        id: `${groupId}:${output.key}`,
        label: output.suffix === undefined ? request.label : `${request.label} ${output.suffix}`,
        color: meta.outputs.length > 1 ? colourFor(request.source, meta.pane, index + outputIndex) : colour,
        style: output.style,
        dashed: output.dashed ?? false,
        width: output.width ?? 1,
        points,
        history,
        last,
      });
    }

    groups.push({
      id: groupId,
      label: request.label,
      pane: meta.pane,
      format: meta.format,
      scale: meta.scale,
      source: request.source,
      meta,
      lines,
      unavailable: lines.length === 0 ? "Not enough bars yet to calculate this indicator." : null,
    });
  };

  requests.forEach((request, index) => render(request, index));
  studies.forEach((request, index) => render(request, index));
  return groups;
}

/** The value a line had at a display candle's close, for the legend. */
export function valueAt(line: ChartLine, displayTs: number, displaySeconds: number): number | null {
  return lastAtOrBefore(line.history, displayTs + displaySeconds);
}

export function studyRequest(
  name: IndicatorName,
  params: Record<string, number>,
  timeframe: string,
): IndicatorRequest {
  const resolved = resolveParams(name, params);
  return {
    id: `study|${name}|${timeframe}|${JSON.stringify(resolved)}`,
    name,
    timeframe,
    params: resolved,
    source: "study",
    role: "study",
    label: indicatorLabel(name, resolved),
  };
}
