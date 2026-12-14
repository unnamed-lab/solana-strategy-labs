import type {
  ReplayCandle,
  ReplayData,
  ReplayEvent,
  ReplayIndicatorValue,
  ReplayPosition,
} from "@/lib/contract/replay";
import { formatPrice, formatSignedUsd, humanise } from "@/lib/format";
import type { IndicatorSeriesIdentity } from "@/lib/charts/series-style";

export interface ReplayChartCandle {
  frameIndex: number;
  sourceIndex: number;
  candle: ReplayCandle;
}

export interface ReplayChartSample {
  frameIndex: number;
  time: number;
  value: number | null;
}

export type ReplayLevelKey = "entry" | "stop" | "target" | "trailing";
export type ReplayChartTone = "pos" | "neg" | "warn" | "accent" | "liq" | "info";
export type ReplayChartMarkerKind = "entry" | "exit" | "liquidation" | "refusal" | "signal" | "pending";

export interface ReplayChartSeries {
  id: string;
  kind: "indicator" | "level";
  label: string;
  pane: "price" | "volume" | "oscillator";
  paneKey: string;
  firstFrame: number;
  level: ReplayLevelKey | null;
  positionId: string | null;
  samples: readonly ReplayChartSample[];
  indicator?: IndicatorSeriesIdentity;
}

export interface ReplayChartMarker {
  id: string;
  seq: number;
  frameIndex: number;
  time: number;
  price: number | null;
  kind: ReplayChartMarkerKind;
  positionId: string | null;
  shape: "arrowUp" | "arrowDown" | "circle" | "square";
  position: "atPriceTop" | "atPriceBottom" | "atPriceMiddle" | "aboveBar";
  tone: ReplayChartTone;
  text: string;
}

export interface ReplayMarkerCounts {
  total: number;
  entry: number;
  exit: number;
  liquidation: number;
  refusal: number;
  signal: number;
  pending: number;
}

export interface ReplayChartEventLocation {
  candleIndex: number;
  frameIndex: number;
  positionId: string | null;
}

export interface ReplayChartIndex {
  poolId: string;
  frameCount: number;
  candles: readonly ReplayChartCandle[];
  candleCounts: readonly number[];
  timestampIndexes: ReadonlyMap<number, number>;
  series: readonly ReplayChartSeries[];
  indicators: readonly ReplayChartSeries[];
  seriesById: ReadonlyMap<string, ReplayChartSeries>;
  seriesUpdates: readonly (readonly string[])[];
  markers: readonly ReplayChartMarker[];
  markerCounts: readonly ReplayMarkerCounts[];
  eventLocations: ReadonlyMap<string, ReplayChartEventLocation>;
}

export type ReplayLinePoint = { time: number; value: number } | { time: number };
export type ReplayLineSegment = { time: number; value: number }[];

interface MutableSeries extends Omit<ReplayChartSeries, "samples"> {
  samples: ReplayChartSample[];
}

type RecordedLevels = Pick<ReplayPosition, "position_id" | "side" | "entry_ts" | "entry_price" | "stop_price" | "target_price" | "trailing_stop">;

const LEVELS: readonly ReplayLevelKey[] = ["entry", "stop", "target", "trailing"];
const EMPTY_COUNTS: ReplayMarkerCounts = { total: 0, entry: 0, exit: 0, liquidation: 0, refusal: 0, signal: 0, pending: 0 };
const PRICE_INDICATORS = new Set(["sma", "ema", "bbands", "donchian", "vwap"]);
const ENTRY_KINDS = new Set(["entry", "entryfill", "entryfilled"]);
const EXIT_KINDS = new Set(["exit", "exitfill", "exitfilled"]);
const EXIT_LABELS: Readonly<Record<string, string>> = {
  signal: "Signal exit",
  stopLoss: "Stop loss",
  takeProfit: "Take profit",
  trailingStop: "Trailing stop",
  maxHold: "Maximum hold",
  poolEnded: "Pool ended",
  riskHalt: "Risk halt",
  liquidation: "Liquidation",
};
const INDICATOR_NAMES: Readonly<Record<string, string>> = {
  sma: "Simple moving average", ema: "Exponential moving average", rsi: "Relative strength index",
  atr: "Average true range", macd: "Moving average convergence divergence", bbands: "Bollinger bands",
  stoch: "Stochastic oscillator", volsma: "Volume simple moving average", donchian: "Donchian channel",
  returns: "Price returns", vwap: "Volume-weighted average price", adx: "Average directional index",
  ema_cross: "Exponential moving average cross", ema_slope: "Exponential moving average slope",
  bollinger_pos: "Bollinger band position", volume_spike: "Volume spike",
};

/** Presentation only: keep provenance bytes intact and strip controls at the UI boundary. */
export function replayChartLabel(value: string, limit = 120): string {
  return value.replace(/[\p{Cc}\p{Cf}]/gu, "").slice(0, limit);
}

export function clampReplayChartCursor(cursor: number, frameCount: number): number {
  if (frameCount <= 0) return -1;
  if (Number.isNaN(cursor)) return 0;
  return Math.min(frameCount - 1, Math.max(0, Math.trunc(cursor)));
}

function countThrough<T>(items: readonly T[], cursor: number, frameOf: (item: T) => number): number {
  let low = 0;
  let high = items.length;
  while (low < high) {
    const middle = Math.floor((low + high) / 2);
    const item = items[middle];
    if (item !== undefined && frameOf(item) <= cursor) low = middle + 1;
    else high = middle;
  }
  return low;
}

export function reachedReplayCandleCount(index: ReplayChartIndex, cursor: number): number {
  return index.candleCounts[clampReplayChartCursor(cursor, index.frameCount)] ?? 0;
}

export function reachedReplayMarkerCounts(index: ReplayChartIndex, cursor: number): ReplayMarkerCounts {
  return index.markerCounts[clampReplayChartCursor(cursor, index.frameCount)] ?? EMPTY_COUNTS;
}

export function projectReplayCandles(index: ReplayChartIndex, cursor: number): readonly ReplayChartCandle[] {
  return index.candles.slice(0, reachedReplayCandleCount(index, cursor));
}

export function projectReplayMarkers(
  index: ReplayChartIndex,
  cursor: number,
  options: { hidden?: ReadonlySet<ReplayChartMarkerKind>; selectedEventId?: string | null; selectedPositionId?: string | null; compact?: boolean } = {},
): readonly ReplayChartMarker[] {
  return index.markers.slice(0, reachedReplayMarkerCounts(index, cursor).total)
    .filter((marker) => marker.id === options.selectedEventId || (!options.hidden?.has(marker.kind)
      && (options.selectedPositionId == null || marker.positionId === options.selectedPositionId)))
    .map((marker) => ({ ...marker, text: !options.compact || marker.id === options.selectedEventId ? marker.text : "" }));
}

export const DEFAULT_TRADE_VIEW = { active: true, completed: true, stop: true, target: true, trailing: true, shade: false };
export type TradeView = typeof DEFAULT_TRADE_VIEW;
export interface TradeLink { entry: ReplayChartMarker; exit: ReplayChartMarker }
export interface TradeHistory {
  closed: ReadonlySet<string>;
  markers: ReplayChartMarker[];
  levels: ReplayChartSeries[];
  links: TradeLink[];
}

/** Reached fills decide status before display filters. Focus is never a history filter. */
export function projectTradeHistory(index: ReplayChartIndex, cursor: number, hidden: ReadonlySet<ReplayChartMarkerKind>,
  view: TradeView = DEFAULT_TRADE_VIEW): TradeHistory {
  const reached = index.markers.slice(0, reachedReplayMarkerCounts(index, cursor).total);
  const entries = new Map<string, ReplayChartMarker>();
  const closed = new Set<string>();
  const links: TradeLink[] = [];
  for (const marker of reached) {
    const id = marker.positionId;
    if (id === null) continue;
    if (marker.kind === "entry") entries.set(id, marker);
    if (marker.kind !== "exit" && marker.kind !== "liquidation") continue;
    closed.add(id);
    const entry = entries.get(id);
    if (entry && view.completed && !hidden.has("entry") && !hidden.has(marker.kind)) links.push({ entry, exit: marker });
  }
  const included = (id: string | null) => id === null || (closed.has(id) ? view.completed : view.active);
  const markers = reached.filter(m => !hidden.has(m.kind) && included(m.positionId));
  const levels = index.series.filter(line => line.firstFrame <= cursor && line.level !== null && included(line.positionId)
    && (line.level === "entry" ? !hidden.has("entry") : view[line.level])).map(line =>
      (line.samples.at(-1)?.frameIndex ?? -1) <= cursor ? line : { ...line, samples: line.samples.slice(0, reachedReplaySampleCount(line, cursor)) });
  return { markers, levels, links, closed };
}

/** Selection is a presentation of an already reached fact, never an implicit seek. */
export function replaySelectedEvent(index: ReplayChartIndex, cursor: number, id: string | null | undefined): ReplayChartEventLocation | null {
  const location = id == null ? undefined : index.eventLocations.get(id);
  return location !== undefined && location.frameIndex <= clampReplayChartCursor(cursor, index.frameCount) ? location : null;
}

export function replayLevelsAt(index: ReplayChartIndex, timestamp: number, cursor: number, positionId?: string | null): ReplayChartSeries[] {
  return index.series.filter((series) => series.kind === "level"
    && (positionId == null || series.positionId === positionId)
    && replaySampleAt(series, timestamp, cursor)?.value != null);
}

/** Last reached candle at or before a timestamp; never snaps a pre-window time forward. */
export function replayTimestampIndex(index: ReplayChartIndex, timestamp: number, cursor: number): number {
  let low = 0;
  let high = reachedReplayCandleCount(index, cursor);
  while (low < high) {
    const middle = Math.floor((low + high) / 2);
    const item = index.candles[middle];
    if (item !== undefined && item.candle.ts <= timestamp) low = middle + 1;
    else high = middle;
  }
  return low - 1;
}

export function reachedReplaySampleCount(series: ReplayChartSeries, cursor: number): number {
  return countThrough(series.samples, cursor, (sample) => sample.frameIndex);
}

export function replayLinePoint(sample: ReplayChartSample): ReplayLinePoint {
  return sample.value === null ? { time: sample.time } : { time: sample.time, value: sample.value };
}

export function projectReplaySeries(series: ReplayChartSeries, cursor: number): ReplayLinePoint[] {
  return series.samples.slice(0, reachedReplaySampleCount(series, cursor)).map(replayLinePoint);
}

/**
 * Projects recorded values into drawable runs. A missing sample, explicit null,
 * or skipped replay frame starts a new run so lightweight-charts never bridges
 * an unavailable interval with a synthetic segment.
 */
export function projectReplaySeriesSegments(series: ReplayChartSeries, cursor: number, intervalSeconds?: number): ReplayLineSegment[] {
  const reached = series.samples.slice(0, reachedReplaySampleCount(series, cursor));
  const segments: ReplayLineSegment[] = [];
  let segment: ReplayLineSegment = [];
  let previous: ReplayChartSample | null = null;

  for (const sample of reached) {
    const contiguous = previous === null || (intervalSeconds === undefined
      ? sample.frameIndex === previous.frameIndex + 1
      : sample.time - previous.time === intervalSeconds);
    if (sample.value === null || !contiguous) {
      if (segment.length > 0) segments.push(segment);
      segment = [];
    }
    if (sample.value !== null) segment.push({ time: sample.time, value: sample.value });
    previous = sample;
  }

  if (segment.length > 0) segments.push(segment);
  return segments;
}

/** Exact samples only. Missing and explicitly null values must not carry an older value. */
export function replaySampleAt(series: ReplayChartSeries, timestamp: number, cursor: number): ReplayChartSample | null {
  let low = 0;
  let high = reachedReplaySampleCount(series, cursor);
  while (low < high) {
    const middle = Math.floor((low + high) / 2);
    const sample = series.samples[middle];
    if (sample !== undefined && sample.time < timestamp) low = middle + 1;
    else high = middle;
  }
  const sample = series.samples[low];
  return sample !== undefined && sample.frameIndex <= cursor && sample.time === timestamp ? sample : null;
}

/** A bounded window in the reached timeline, including just half a bar of edge padding. */
export function replayFollowRange(count: number, initialBars = 60): { from: number; to: number } | null {
  if (count <= 0) return null;
  const bars = Number.isFinite(initialBars) ? Math.max(1, Math.trunc(initialBars)) : 60;
  return { from: Math.max(-0.5, count - bars - 0.5), to: count - 0.5 };
}

export function replayFocusRange(count: number, candleIndex: number, bars: number): { from: number; to: number } | null {
  if (count <= 0 || candleIndex < 0 || candleIndex >= count) return null;
  const width = Math.min(count, Number.isFinite(bars) ? Math.max(1, Math.trunc(bars)) : 60);
  const from = Math.max(-0.5, Math.min(candleIndex - width / 2, count - width - 0.5));
  return { from, to: Math.min(count - 0.5, from + width) };
}

function canonicalParameters(parameters: ReplayIndicatorValue["parameters"]): string {
  return Object.entries(parameters).sort(([left], [right]) => left.localeCompare(right))
    .map(([key, value]) => `${key}=${JSON.stringify(value)}`).join(", ");
}

function indicatorSeries(sample: ReplayIndicatorValue, frameIndex: number): MutableSeries {
  const parameters = canonicalParameters(sample.parameters);
  const name = sample.name.toLowerCase();
  const pane = PRICE_INDICATORS.has(name) ? "price" : name === "volsma" ? "volume" : "oscillator";
  return {
    id: `indicator:${sample.key}`,
    kind: "indicator",
    indicator: { name: sample.name, parameters: sample.parameters, component: sample.component },
    label: replayChartLabel(`${INDICATOR_NAMES[name] ?? sample.name}${parameters === "" ? "" : ` (${parameters})`} · ${sample.tf}${sample.component === null ? "" : ` · ${sample.component}`}`, 240),
    pane,
    paneKey: `${name}:${sample.tf}:${parameters}`,
    firstFrame: frameIndex,
    level: null,
    positionId: null,
    samples: [],
  };
}

function appendSample(series: MutableSeries, sample: ReplayChartSample): void {
  const last = series.samples[series.samples.length - 1];
  if (last?.time === sample.time) series.samples[series.samples.length - 1] = sample;
  else series.samples.push(sample);
}

function recordLevels(
  series: Map<string, MutableSeries>,
  position: RecordedLevels,
  bar: ReplayChartCandle,
): void {
  if (position.entry_ts > bar.candle.ts) return;
  const values: Record<ReplayLevelKey, number | null> = {
    entry: position.entry_price,
    stop: position.stop_price,
    target: position.target_price,
    trailing: position.trailing_stop,
  };
  for (const level of LEVELS) {
    const id = `position:${position.position_id}:${level}`;
    let line = series.get(id);
    if (line === undefined) {
      line = {
        id, kind: "level", label: `${humanise(position.side)} ${level === "trailing" ? "trailing stop" : level === "stop" ? "stop loss" : level}`,
        pane: "price", paneKey: "price", firstFrame: bar.frameIndex, level, positionId: position.position_id, samples: [],
      };
      series.set(id, line);
    }
    appendSample(line, { frameIndex: bar.frameIndex, time: bar.candle.ts, value: values[level] });
  }
}

function recordedEventPosition(event: ReplayEvent): RecordedLevels | null {
  // Only the explicit contemporaneous position snapshot is a level source.
  // A completed `evidence.trade` can contain eventual stops and exits: never read it here.
  const position = event.evidence.position;
  if (position === null || typeof position !== "object" || Array.isArray(position)) return null;
  const { position_id: id, side, entry_ts: ts, entry_price: entry, stop_price: stop, target_price: target, trailing_stop: trailing } = position;
  if (typeof id !== "string" || (side !== "long" && side !== "short") || typeof ts !== "number" || typeof entry !== "number") return null;
  if (!(stop === null || typeof stop === "number") || !(target === null || typeof target === "number") || !(trailing === null || typeof trailing === "number")) return null;
  return { position_id: id, side, entry_ts: ts, entry_price: entry, stop_price: stop, target_price: target, trailing_stop: trailing };
}

function eventLevels(event: ReplayEvent, bar: ReplayChartCandle, known: ReadonlyMap<string, RecordedLevels>): RecordedLevels | null {
  const snapshot = recordedEventPosition(event);
  if (snapshot !== null) return snapshot;
  if (event.position_id === null) return null;
  const kind = event.kind.toLowerCase().replace(/[^a-z]/g, "");
  const entry = ENTRY_KINDS.has(kind);
  if (!entry && !EXIT_KINDS.has(kind) && kind !== "stopupdated" && kind !== "liquidation" && kind !== "liquidationfill") return null;
  const previous = known.get(event.position_id);
  let position: RecordedLevels;
  if (previous !== undefined) position = { ...previous };
  else if (entry && event.side !== null && event.price !== null) {
    position = {
      position_id: event.position_id, side: event.side, entry_ts: bar.candle.ts, entry_price: event.price,
      stop_price: null, target_price: null, trailing_stop: null,
    };
  } else return null;
  // These are the recorder's contemporaneous fields, not the completed trade.
  const fields = { stop_price: "stop_loss_price", target_price: "target_price", trailing_stop: "trailing_stop" } as const;
  for (const [destination, source] of Object.entries(fields)) {
    const value = event.evidence[source];
    if (value === null || typeof value === "number") position[destination as keyof typeof fields] = value;
  }
  if (event.kind === "stopUpdated" && event.phase === "trailing") {
    const value = event.evidence.after;
    if (value === null || typeof value === "number") position.trailing_stop = value;
  }
  return position;
}

function markerForEvent(event: ReplayEvent, bar: ReplayChartCandle): ReplayChartMarker | null {
  const kind = event.kind.toLowerCase().replace(/[^a-z]/g, "");
  const signal = kind === "signal" && event.evidence.status === "true";
  const pending = kind === "pending";
  if (signal || pending) {
    const action = typeof event.evidence.action === "string" ? event.evidence.action
      : typeof event.evidence.rule === "string" ? event.evidence.rule : "";
    return {
      id: event.id, seq: event.seq, frameIndex: event.frame_index, time: bar.candle.ts,
      price: null, positionId: event.position_id, kind: signal ? "signal" : "pending",
      shape: signal ? "circle" : "square", position: "aboveBar", tone: "info",
      text: `${signal ? "Signal true" : "Pending"}${action === "" ? "" : ` · ${replayChartLabel(action, 40)}`} (not a fill)`,
    };
  }
  const reason = typeof event.evidence.exit_reason === "string" ? event.evidence.exit_reason
    : EXIT_LABELS[event.detail] === undefined ? null : event.detail;
  const liquidated = kind === "liquidation" || kind === "liquidationfill" || (EXIT_KINDS.has(kind) && reason === "liquidation");
  const refused = kind.includes("refus") || kind.includes("reject");
  const entry = ENTRY_KINDS.has(kind);
  const exit = EXIT_KINDS.has(kind);
  if (!liquidated && !refused && !entry && !exit) return null;
  if (event.price === null && !refused) return null;
  const long = event.side !== "short";
  const category = liquidated ? "liquidation" : refused ? "refusal" : entry ? "entry" : "exit";
  const price = refused ? null : event.price;
  const label = liquidated ? "Liquidation" : refused ? `${event.side === null ? "Entry" : humanise(event.side)} refused`
    : entry ? `${long ? "Long" : "Short"} entry` : reason === null ? "Exit" : EXIT_LABELS[reason] ?? humanise(reason);
  return {
    id: event.id, seq: event.seq, frameIndex: event.frame_index, time: bar.candle.ts,
    price, kind: category, positionId: event.position_id,
    shape: liquidated || refused ? "square" : entry ? long ? "arrowUp" : "arrowDown" : "circle",
    position: price === null ? "aboveBar" : liquidated ? "atPriceMiddle" : entry === long ? "atPriceBottom" : "atPriceTop",
    tone: liquidated ? "liq" : refused ? "warn" : entry ? long ? "pos" : "neg" : event.pnl_usd !== null && event.pnl_usd < 0 ? "neg" : "pos",
    text: `${replayChartLabel(label, 64)}${price === null ? " (no fill)" : ` $${formatPrice(price)}`}${!entry && !refused && event.pnl_usd !== null ? ` · PnL ${formatSignedUsd(event.pnl_usd)}` : ""}`,
  };
}

/** Build once per immutable artifact/pool, never once per playback tick. No indicator maths. */
export function buildReplayChartIndex(data: ReplayData, poolId: string): ReplayChartIndex {
  const candles: ReplayChartCandle[] = [];
  const candleCounts: number[] = [];
  const timestampIndexes = new Map<number, number>();
  const sourceIndexes = new Map<number, ReplayChartCandle>();
  const frameBars = new Map<number, ReplayChartCandle>();
  const series = new Map<string, MutableSeries>();
  const indicators = new Map<string, MutableSeries>();
  const knownPositions = new Map<string, RecordedLevels>();
  const eventsByFrame = new Map<number, ReplayEvent[]>();
  const markers: ReplayChartMarker[] = [];
  const markerCounts: ReplayMarkerCounts[] = [];
  const eventLocations = new Map<string, ReplayChartEventLocation>();

  for (const event of data.events) {
    if (event.pool_id !== poolId) continue;
    const events = eventsByFrame.get(event.frame_index) ?? [];
    events.push(event);
    eventsByFrame.set(event.frame_index, events);
  }

  for (const frame of data.frames) {
    const active = frame.active_candles.find((item) => item.pool_id === poolId);
    if (active !== undefined && active.candle.ts <= frame.ts && !timestampIndexes.has(active.candle.ts)) {
      const bar = { frameIndex: frame.frame_index, sourceIndex: active.index, candle: active.candle };
      timestampIndexes.set(active.candle.ts, candles.length);
      sourceIndexes.set(active.index, bar);
      frameBars.set(frame.frame_index, bar);
      candles.push(bar);
    }
    candleCounts.push(candles.length);
    const bar = frameBars.get(frame.frame_index);
    const counts = { ...(markerCounts[markerCounts.length - 1] ?? EMPTY_COUNTS) };
    for (const event of (eventsByFrame.get(frame.frame_index) ?? []).sort((left, right) => left.seq - right.seq)) {
      const target = event.candle_index === null ? bar : sourceIndexes.get(event.candle_index);
      // Never move an execution onto a different bar, or onto another pool's clock.
      if (target === undefined || target.frameIndex !== event.frame_index || event.ts < target.candle.ts || event.ts > frame.close_ts) continue;
      const knownAt = event.evidence.known_at_ts;
      if (typeof knownAt === "number" && knownAt > frame.close_ts) continue;
      const candleIndex = timestampIndexes.get(target.candle.ts);
      if (candleIndex === undefined) continue;
      eventLocations.set(event.id, { candleIndex, frameIndex: event.frame_index, positionId: event.position_id });
      const marker = markerForEvent(event, target);
      if (marker !== null) {
        markers.push(marker);
        counts.total += 1;
        counts[marker.kind] += 1;
      }
      const position = eventLevels(event, target, knownPositions);
      if (position !== null) {
        knownPositions.set(position.position_id, position);
        recordLevels(series, position, target);
      }
    }
    markerCounts.push(counts);
    if (bar === undefined) continue;

    const sampled = new Set<string>();
    for (const sample of frame.indicator_values) {
      if (sample.pool_id !== poolId) continue;
      const id = `indicator:${sample.key}`;
      const line = indicators.get(id) ?? indicatorSeries(sample, frame.frame_index);
      series.set(id, line);
      indicators.set(id, line);
      sampled.add(id);
      appendSample(line, {
        frameIndex: frame.frame_index, time: bar.candle.ts,
        value: sample.known_at_ts <= frame.close_ts ? sample.value : null,
      });
    }
    for (const line of indicators.values()) {
      if (!sampled.has(line.id)) {
        appendSample(line, { frameIndex: frame.frame_index, time: bar.candle.ts, value: null });
      }
    }
    for (const position of frame.positions) {
      if (position.pool_id === poolId) {
        // stop_price is the effective stop, which may already be the trailing
        // level. Keep the recorded initial stop loss distinct from that ratchet.
        const levels = { ...position, stop_price: position.stop_loss_price };
        knownPositions.set(position.position_id, levels);
        recordLevels(series, levels, bar);
      }
    }
  }

  const lines = [...series.values()];
  const seriesUpdates: string[][] = Array.from({ length: data.frames.length }, () => []);
  for (const line of lines) {
    for (const sample of line.samples) seriesUpdates[sample.frameIndex]?.push(line.id);
  }
  return {
    poolId, frameCount: data.frames.length, candles, candleCounts, timestampIndexes,
    series: lines, indicators: [...indicators.values()], seriesById: series, seriesUpdates, markers, markerCounts, eventLocations,
  };
}
