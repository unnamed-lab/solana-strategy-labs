"use client";

import {
  AreaSeries,
  CandlestickSeries,
  ColorType,
  CrosshairMode,
  HistogramSeries,
  LastPriceAnimationMode,
  LineSeries,
  LineStyle,
  LineType,
  createChart,
  createSeriesMarkers,
  type CandlestickData,
  type HistogramData,
  type IChartApi,
  type IPriceLine,
  type ISeriesApi,
  type ISeriesMarkersPluginApi,
  type LineData,
  type MouseEventParams,
  type SeriesMarker,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";
import { HugeiconsIcon } from "@hugeicons/react";
import {
  Add01Icon,
  ArrowDown01Icon,
  Calendar03Icon,
  ChartAreaIcon,
  ChartCandlestickIcon,
  ChartLineIcon,
  FunctionIcon,
  Maximize01Icon,
  MinusSignIcon,
  RefreshIcon,
} from "@hugeicons/core-free-icons";
import { useEffect, useId, useMemo, useRef, useState } from "react";

import type { ReplayData } from "@/lib/contract/replay";
import { IndicatorLegend } from "@/components/charts/indicator-legend";
import { OhlcvLegend } from "@/components/lab/ohlcv-legend";
import { oscillatorGuides, tooltipPosition } from "@/lib/charts/presentation";
import { readCandle } from "@/lib/lab/ohlcv";
import { SolanaMark } from "@/components/ui/token-icon";
import { formatCompact, formatNumber, formatPrice, formatTimestamp } from "@/lib/format";
import {
  buildReplayChartIndex,
  clampReplayChartCursor,
  projectReplayMarkers,
  projectReplaySeriesSegments,
  reachedReplayCandleCount,
  reachedReplayMarkerCounts,
  replayChartLabel,
  replayFocusRange,
  replayFollowRange,
  replayLevelsAt,
  replaySampleAt,
  replaySelectedEvent,
  type ReplayChartIndex,
  type ReplayChartMarker,
  type ReplayChartMarkerKind,
  type ReplayChartSeries,
  type ReplayChartTone,
} from "@/lib/replay/chart-data";
import {
  buildReplayVisualStudy,
  replayIndicatorPalette,
  replayIndicatorShortLabel,
  replayPricePoint,
  replayTimeframeSeconds,
  replayVisibleBars,
  type ReplayChartMode,
  type ReplayChartWindow,
  type ReplayVisualIndicator,
  type ReplayVisualStudy,
} from "@/lib/replay/chart-preferences";

export interface ReplayChartProps {
  data: ReplayData;
  cursor: number;
  poolId: string;
  initialBars?: number;
  reducedMotion?: boolean;
  onInspect?: (frame: number) => void;
  selectedEventId?: string | null;
  selectedPositionId?: string | null;
  onSelectEvent?: (id: string) => void;
  onExpand?: () => void;
  onPoolChange?: (id: string) => void;
  onTogglePlayback?: () => void;
  expanded?: boolean;
}

interface ChartColours extends Record<ReplayChartTone, string> {
  text: string;
  muted: string;
  border: string;
  surface: string;
  indicators: readonly string[];
}

type PriceSeries = ISeriesApi<"Candlestick" | "Line" | "Area">;

interface ChartRuntime {
  chart: IChartApi;
  candles: ISeriesApi<"Candlestick">;
  closeLine: ISeriesApi<"Line">;
  closeArea: ISeriesApi<"Area">;
  price: PriceSeries;
  mode: ReplayChartMode;
  volume: ISeriesApi<"Histogram">;
  markers: ISeriesMarkersPluginApi<Time>;
  markerKey: string;
  lines: Map<string, ISeriesApi<"Line">[]>;
  axisLabels: Map<string, { owner: PriceSeries; line: IPriceLine }>;
  paneIndexes: Map<string, number>;
  suppressedIndicators: ReadonlySet<string>;
  colours: ChartColours;
  indicatorPalette: ReadonlyMap<string, number>;
  prices: CandlestickData<Time>[];
  closes: LineData<Time>[];
  volumes: HistogramData<Time>[];
  cursor: number;
  candleCount: number;
  following: boolean;
  visibleBars: number;
  intervalSeconds: number | undefined;
  annotationSources: AnnotationSource[];
  updateAnnotations: () => void;
  resize: () => void;
}

interface Inspection {
  index: ReplayChartIndex;
  candleIndex: number;
  atCursor: number;
  announcement: string;
  left?: number;
  top?: number;
}

interface AnnotationSource {
  id: string;
  time: number;
  price: number;
  colour: string;
  label: string;
  above: boolean;
  eventId?: string;
}

interface ChartAnnotation extends AnnotationSource {
  left: number;
  top: number;
  anchorLeft: number;
  anchorTop: number;
}

interface Presentation {
  mode: ReplayChartMode;
  hiddenMarkers: ReadonlySet<ReplayChartMarkerKind>;
  hiddenIndicators: ReadonlySet<string>;
  removedIndicators: ReadonlySet<string>;
  selectedEventId?: string | null;
  selectedPositionId?: string | null;
  timestamp: number | undefined;
}

const MARKER_CATEGORIES: readonly { kind: ReplayChartMarkerKind; label: string }[] = [
  { kind: "entry", label: "Entry fills" }, { kind: "exit", label: "Exit fills" },
  { kind: "liquidation", label: "Liquidations" }, { kind: "refusal", label: "Refusals" },
  { kind: "signal", label: "True signals (not fills)" }, { kind: "pending", label: "Pending (not fills)" },
];
const CONTROL = "min-h-11 rounded-input border border-line-strong bg-surface-2 px-3 text-xs text-ink hover:bg-surface-3 focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50";
const TOOL = "inline-flex h-10 shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-md border border-line px-2 text-[11px] font-medium text-ink hover:bg-surface-3 focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-40 sm:h-8";
const INDICATOR_COLOURS = ["var(--indicator-1, var(--info))", "var(--indicator-2, var(--warn))", "var(--info)", "var(--warn)", "var(--pos)", "var(--neg)"] as const;

function readColours(element: HTMLElement): ChartColours {
  const style = getComputedStyle(element);
  const token = (name: string) => style.getPropertyValue(name).trim() || style.color;
  return {
    text: token("--text"), muted: token("--muted"), border: token("--border"),
    surface: token("--surface-2"), pos: token("--pos"), neg: token("--neg"),
    warn: token("--warn"), accent: token("--accent"), liq: token("--liq"), info: token("--info"),
    indicators: [style.getPropertyValue("--indicator-1").trim() || token("--info"), style.getPropertyValue("--indicator-2").trim() || token("--warn"), token("--info"), token("--warn"), token("--pos"), token("--neg")],
  };
}

function translucent(colour: string, alpha: number): string {
  const hex = /^#([0-9a-f]{6})$/i.exec(colour)?.[1];
  if (hex === undefined) return colour;
  const rgb = [0, 2, 4].map((offset) => parseInt(hex.slice(offset, offset + 2), 16));
  return `rgba(${rgb.join(", ")}, ${alpha})`;
}

function ChartPopover({ title, icon, children, testId }: {
  title: string;
  icon?: React.ComponentProps<typeof HugeiconsIcon>["icon"];
  children: React.ReactNode;
  testId?: string;
}): React.JSX.Element {
  const id = useId();
  const [position, setPosition] = useState({ left: 8, top: 8, maxHeight: 540 });
  return <>
    <button type="button" popoverTarget={id} aria-haspopup="dialog" className={TOOL}
      onClick={(event) => {
        const rect = event.currentTarget.getBoundingClientRect();
        const below = globalThis.innerHeight - rect.bottom - 14;
        const above = rect.top - 14;
        const top = below < 260 && above > below ? Math.max(8, rect.top - Math.min(540, above)) : rect.bottom + 6;
        setPosition({ left: Math.max(8, Math.min(rect.left, globalThis.innerWidth - 360)), top, maxHeight: Math.min(540, globalThis.innerHeight - top - 8) });
      }}>
      {icon === undefined ? null : <HugeiconsIcon icon={icon} size={14} aria-hidden />}{title}<HugeiconsIcon icon={ArrowDown01Icon} size={12} aria-hidden />
    </button>
    <div id={id} popover="auto" role="dialog" aria-label={`${title} settings`} data-testid={testId}
      className="scroll-slim fixed inset-auto m-0 max-h-[min(540px,calc(100dvh-80px))] w-[min(352px,calc(100vw-16px))] overflow-y-auto rounded-input border border-line-strong bg-surface-2 p-4 text-ink shadow-lg"
      style={position}>{children}</div>
  </>;
}

function chartMarker(marker: ReplayChartMarker, colours: ChartColours): SeriesMarker<Time> {
  const base = {
    id: marker.id, time: marker.time as UTCTimestamp, shape: marker.shape,
    text: marker.text, color: colours[marker.tone], size: marker.text === "" ? 0.7 : 1.2,
  };
  return marker.price === null ? { ...base, position: "aboveBar" }
    : { ...base, position: marker.position, price: marker.price };
}

function lineColour(runtime: ChartRuntime, definition: ReplayChartSeries): string {
  return definition.level === "stop" ? runtime.colours.neg : definition.level === "target" ? runtime.colours.pos
    : definition.level === "trailing" ? runtime.colours.warn : definition.id.startsWith("indicator:") ? runtime.colours.indicators[runtime.indicatorPalette.get(definition.id) ?? 0] ?? runtime.colours.info
      : definition.id.startsWith("visual:") ? runtime.colours.info : runtime.colours.accent;
}

function ensureLine(runtime: ChartRuntime, definition: ReplayChartSeries, segmentIndex: number): ISeriesApi<"Line"> {
  const existing = runtime.lines.get(definition.id) ?? [];
  const existingSegment = existing[segmentIndex];
  if (existingSegment !== undefined) return existingSegment;
  let pane = definition.pane === "price" || definition.pane === "volume" ? 0 : 1;
  if (definition.pane === "oscillator") {
    const known = runtime.paneIndexes.get(definition.paneKey);
    if (known !== undefined) pane = known;
    else {
      pane = runtime.chart.addPane(true).paneIndex();
      runtime.paneIndexes.set(definition.paneKey, pane);
    }
  }
  const boundedOscillator = definition.label.startsWith("Relative strength index") || definition.label.startsWith("Stochastic oscillator");
  const line = runtime.chart.addSeries(LineSeries, {
    color: lineColour(runtime, definition), lineWidth: 1,
    lineStyle: definition.level === "entry" || definition.kind === "indicator" ? LineStyle.Solid : LineStyle.Dashed,
    lineType: definition.kind === "level" ? LineType.WithSteps : LineType.Simple,
    lineVisible: true, pointMarkersVisible: false,
    lastValueVisible: definition.pane === "oscillator", priceLineVisible: false, crosshairMarkerVisible: false,
    lastPriceAnimation: LastPriceAnimationMode.Disabled,
    priceScaleId: definition.pane === "volume" ? "volume" : undefined,
    priceFormat: definition.pane === "volume" ? { type: "volume" } : {
      type: "custom", formatter: (value: number) => formatNumber(value, 4), minMove: 0.000001,
    },
    ...(boundedOscillator ? { autoscaleInfoProvider: () => ({ priceRange: { minValue: 0, maxValue: 100 } }) } : {}),
  }, pane);
  if (definition.pane === "oscillator") line.priceScale().applyOptions({ scaleMargins: { top: 0.28, bottom: 0.12 } });
  if (segmentIndex === 0 && boundedOscillator) {
    for (const price of oscillatorGuides(definition.label.startsWith("Relative strength index") ? "rsi" : "stoch")) {
      line.createPriceLine({ price, color: runtime.colours.muted, lineStyle: LineStyle.Dashed, lineWidth: 1, axisLabelVisible: false, title: "" });
    }
  }
  runtime.lines.set(definition.id, [...existing, line]);
  runtime.resize();
  return line;
}

function removeLine(runtime: ChartRuntime, id: string): void {
  const lines = runtime.lines.get(id);
  if (lines === undefined) return;
  const paneIndexes = [...new Set(lines.map((line) => line.getPane().paneIndex()))].sort((left, right) => right - left);
  for (const line of lines) runtime.chart.removeSeries(line);
  runtime.lines.delete(id);
  for (const paneIndex of paneIndexes) {
    if (paneIndex > 0 && runtime.chart.panes()[paneIndex]?.getSeries().length === 0) {
      runtime.chart.removePane(paneIndex);
      for (const [key, value] of runtime.paneIndexes) {
        if (value === paneIndex) runtime.paneIndexes.delete(key);
        else if (value > paneIndex) runtime.paneIndexes.set(key, value - 1);
      }
    }
  }
  runtime.resize();
}

function paintLine(runtime: ChartRuntime, definition: ReplayChartSeries, cursor: number, forward: boolean): void {
  const segments = projectReplaySeriesSegments(definition, cursor, runtime.intervalSeconds);
  const existing = runtime.lines.get(definition.id) ?? [];
  for (let segmentIndex = 0; segmentIndex < segments.length; segmentIndex += 1) {
    const line = ensureLine(runtime, definition, segmentIndex);
    const points = segments[segmentIndex]?.map((point) => ({ ...point, time: point.time as UTCTimestamp })) ?? [];
    line.applyOptions({ pointMarkersVisible: points.length === 1, pointMarkersRadius: 2 });
    const previousCount = line.data().length;
    if (forward && previousCount > 0 && previousCount <= points.length) {
      for (const point of points.slice(previousCount - 1)) line.update(point);
    } else line.setData(points);
  }
  for (let segmentIndex = segments.length; segmentIndex < existing.length; segmentIndex += 1) {
    existing[segmentIndex]?.setData([]);
    existing[segmentIndex]?.applyOptions({ visible: false });
  }
  for (let segmentIndex = 0; segmentIndex < segments.length; segmentIndex += 1) {
    runtime.lines.get(definition.id)?.[segmentIndex]?.applyOptions({ visible: true });
  }
}

function follow(runtime: ChartRuntime): void {
  const range = replayFollowRange(runtime.candleCount, runtime.visibleBars);
  if (range !== null) runtime.chart.timeScale().setVisibleLogicalRange(range);
}

function paint(runtime: ChartRuntime, index: ReplayChartIndex, cursor: number): void {
  if (runtime.cursor === cursor) return;
  const count = reachedReplayCandleCount(index, cursor);
  const forward = runtime.cursor >= 0 && cursor > runtime.cursor;
  const range = runtime.chart.timeScale().getVisibleLogicalRange();
  if (forward) {
    for (let offset = runtime.candleCount; offset < count; offset += 1) {
      const price = runtime.prices[offset];
      const close = runtime.closes[offset];
      const volume = runtime.volumes[offset];
      if (price !== undefined) runtime.candles.update(price);
      if (close !== undefined) { runtime.closeLine.update(close); runtime.closeArea.update(close); }
      if (volume !== undefined) runtime.volume.update(volume);
    }
  } else {
    runtime.chart.clearCrosshairPosition();
    runtime.candles.setData(runtime.prices.slice(0, count));
    runtime.closeLine.setData(runtime.closes.slice(0, count));
    runtime.closeArea.setData(runtime.closes.slice(0, count));
    runtime.volume.setData(runtime.volumes.slice(0, count));
  }
  const changed = forward ? new Set<string>() : new Set(runtime.lines.keys());
  const start = forward ? runtime.cursor + 1 : 0;
  for (let frame = start; frame <= cursor; frame += 1) {
    for (const id of index.seriesUpdates[frame] ?? []) changed.add(id);
  }
  for (const id of changed) {
    const definition = index.seriesById.get(id);
    if (definition !== undefined && !runtime.suppressedIndicators.has(id)) paintLine(runtime, definition, cursor, forward);
  }
  runtime.cursor = cursor;
  runtime.candleCount = count;
  const close = index.candles[count - 1]?.candle.c;
  if (close !== undefined) {
    const precision = close >= 100 ? 2 : close >= 1 ? 4 : 6;
    const priceFormat = { type: "price" as const, precision, minMove: 10 ** -precision };
    runtime.candles.applyOptions({ priceFormat });
    runtime.closeLine.applyOptions({ priceFormat });
    runtime.closeArea.applyOptions({ priceFormat });
  }
  if (runtime.following || range === null || range.from >= count - 1) follow(runtime);
  else if (count > 0) runtime.chart.timeScale().setVisibleLogicalRange({
    from: Math.max(-0.5, Math.min(range.from, count - 1)), to: Math.min(count - 0.5, range.to),
  });
}

function present(runtime: ChartRuntime, index: ReplayChartIndex, cursor: number, settings: Presentation): void {
  if (settings.mode !== runtime.mode) {
    runtime.markers.detach();
    for (const { owner, line } of runtime.axisLabels.values()) owner.removePriceLine(line);
    runtime.axisLabels.clear();
    runtime.candles.applyOptions({ visible: settings.mode === "candlestick" });
    runtime.closeLine.applyOptions({ visible: settings.mode === "line" });
    runtime.closeArea.applyOptions({ visible: settings.mode === "area" });
    runtime.price = settings.mode === "candlestick" ? runtime.candles : settings.mode === "line" ? runtime.closeLine : runtime.closeArea;
    runtime.markers = createSeriesMarkers(runtime.price, [], { autoScale: true });
    runtime.mode = settings.mode;
    runtime.markerKey = "";
  }
  const counts = reachedReplayMarkerCounts(index, cursor);
  const markerKey = JSON.stringify([
    MARKER_CATEGORIES.filter(({ kind }) => !settings.hiddenMarkers.has(kind)).map(({ kind }) => counts[kind]),
    [...settings.hiddenMarkers], settings.selectedEventId, replaySelectedEvent(index, cursor, settings.selectedEventId)?.frameIndex,
    settings.selectedPositionId,
  ]);
  if (runtime.markerKey !== markerKey) {
    const markers = projectReplayMarkers(index, cursor, { ...settings, hidden: settings.hiddenMarkers, compact: true });
    runtime.markers.setMarkers(markers.map((marker) => chartMarker(marker.price === null ? marker : { ...marker, text: "" }, runtime.colours)));
    runtime.markerKey = markerKey;
  }
  const levels = settings.timestamp === undefined ? [] : replayLevelsAt(index, settings.timestamp, cursor, settings.selectedPositionId);
  const relevantPositions = new Set(levels.map((level) => level.positionId));
  runtime.suppressedIndicators = new Set([...settings.hiddenIndicators, ...settings.removedIndicators]);
  for (const definition of index.series) {
    if (definition.kind === "indicator" && (runtime.suppressedIndicators.has(definition.id) || definition.firstFrame > cursor)) {
      removeLine(runtime, definition.id);
      continue;
    }
    if (definition.kind === "indicator" && definition.firstFrame <= cursor && !runtime.lines.has(definition.id)) {
      paintLine(runtime, definition, cursor, false);
    }
    const visible = definition.kind === "level"
      ? settings.selectedPositionId != null ? definition.positionId === settings.selectedPositionId : relevantPositions.has(definition.positionId)
      : !settings.hiddenIndicators.has(definition.id) && !settings.removedIndicators.has(definition.id);
    for (const line of runtime.lines.get(definition.id) ?? []) line.applyOptions({ visible });
  }
  const wantedLabels = new Set(levels.map((level) => level.id));
  for (const [id, label] of runtime.axisLabels) {
    if (!wantedLabels.has(id)) { label.owner.removePriceLine(label.line); runtime.axisLabels.delete(id); }
  }
  for (const level of levels) {
    const value = replaySampleAt(level, settings.timestamp ?? 0, cursor)?.value;
    if (value == null) continue;
    const options = {
      price: value, title: level.label, color: lineColour(runtime, level), lineVisible: false,
      axisLabelVisible: true, axisLabelColor: runtime.colours.surface, axisLabelTextColor: runtime.colours.text,
    };
    const existing = runtime.axisLabels.get(level.id);
    if (existing === undefined) runtime.axisLabels.set(level.id, { owner: runtime.price, line: runtime.price.createPriceLine(options) });
    else existing.line.applyOptions(options);
  }
  runtime.annotationSources = projectReplayMarkers(index, cursor, { ...settings, hidden: settings.hiddenMarkers, compact: true })
    .filter((marker) => marker.price !== null)
    .map((marker) => ({
      id: marker.id, time: marker.time, price: marker.price ?? 0, colour: runtime.colours[marker.tone],
      label: marker.kind === "entry" ? marker.shape === "arrowDown" ? "SHORT" : "LONG" : marker.kind === "liquidation" ? "LIQUIDATED" : "EXIT",
      above: marker.position !== "atPriceTop", eventId: marker.id,
    }));
  for (const definition of index.series) {
    if (definition.kind !== "level" || definition.level === "entry") continue;
    const visible = settings.selectedPositionId != null ? definition.positionId === settings.selectedPositionId : relevantPositions.has(definition.positionId);
    if (!visible) continue;
    const segments = projectReplaySeriesSegments(definition, cursor, runtime.intervalSeconds);
    const sample = segments[segments.length - 1]?.at(-1);
    if (sample === undefined) continue;
    runtime.annotationSources.push({
      id: definition.id, time: sample.time, price: sample.value, colour: lineColour(runtime, definition),
      label: definition.level === "stop" ? "STOP LOSS" : definition.level === "target" ? "TAKE PROFIT" : "TRAILING STOP", above: true,
    });
  }
  runtime.updateAnnotations();
}

export function ReplayChart({ data, cursor, poolId, initialBars, reducedMotion, ...selection }: ReplayChartProps): React.JSX.Element {
  const index = useMemo(() => buildReplayChartIndex(data, poolId), [data, poolId]);
  const identity = `${data.descriptor.run_id}:${data.descriptor.artifact_hash ?? data.descriptor.manifest_hash}:${poolId}`;
  return <ReplayChartSurface key={identity} data={data} index={index} cursor={cursor} initialBars={initialBars ?? 60} reducedMotion={reducedMotion ?? false} {...selection} />;
}

type SurfaceProps = Omit<ReplayChartProps, "poolId" | "initialBars" | "reducedMotion"> & {
  index: ReplayChartIndex; initialBars: number; reducedMotion: boolean;
};

function ReplayChartSurface({ data, index, cursor: rawCursor, initialBars, reducedMotion, onInspect, onSelectEvent, onExpand, onPoolChange, onTogglePlayback, expanded = false, selectedEventId, selectedPositionId }: SurfaceProps): React.JSX.Element {
  const cursor = clampReplayChartCursor(rawCursor, index.frameCount);
  const host = useRef<HTMLDivElement>(null);
  const expandButton = useRef<HTMLButtonElement>(null);
  const wasExpanded = useRef(expanded);
  const runtime = useRef<ChartRuntime | null>(null);
  const input = useRef({ index, cursor, onInspect, onSelectEvent, window: "auto" as ReplayChartWindow, initialBars, intervalSeconds: replayTimeframeSeconds(data.descriptor.base_timeframe) });
  const [mode, setMode] = useState<ReplayChartMode>("candlestick");
  const [window, setWindow] = useState<ReplayChartWindow>("auto");
  const [following, setFollowing] = useState(true);
  const [inspection, setInspection] = useState<Inspection | null>(null);
  const [annotations, setAnnotations] = useState<readonly ChartAnnotation[]>([]);
  const [paneLabels, setPaneLabels] = useState<readonly { key: string; top: number }[]>([]);
  const [hiddenMarkers, setHiddenMarkers] = useState<ReadonlySet<ReplayChartMarkerKind>>(() => new Set(["signal", "pending"]));
  const [hiddenIndicators, setHiddenIndicators] = useState<ReadonlySet<string>>(() => new Set());
  const [removedIndicators, setRemovedIndicators] = useState<ReadonlySet<string>>(() => new Set());
  const [visual, setVisual] = useState<ReplayVisualStudy | null>(null);
  const [studyKind, setStudyKind] = useState<ReplayVisualIndicator>("ema");
  const [studyPeriod, setStudyPeriod] = useState("20");
  const [previousCursor, setPreviousCursor] = useState(cursor);
  if (cursor !== previousCursor) {
    setPreviousCursor(cursor);
    if (cursor < previousCursor && inspection?.atCursor !== cursor) setInspection(null);
  }
  const visualSeries = useMemo(() => visual === null ? null : buildReplayVisualStudy(index, data.descriptor.base_timeframe, visual), [index, data.descriptor.base_timeframe, visual]);
  const indicatorPalette = useMemo(() => replayIndicatorPalette(index.indicators.map((series) => series.id)), [index]);
  const hintId = useId();
  const count = reachedReplayCandleCount(index, cursor);
  const markerCounts = reachedReplayMarkerCounts(index, cursor);
  const selectedEvent = replaySelectedEvent(index, cursor, selectedEventId);
  const selected = inspection?.index === index && inspection.atCursor <= cursor && inspection.candleIndex < count ? inspection : null;
  const selectedIndex = selected?.candleIndex ?? selectedEvent?.candleIndex ?? count - 1;
  const shown = index.candles[selectedIndex];
  const candleEvents = shown === undefined ? [] : projectReplayMarkers(index, cursor)
    .filter((marker) => marker.time === shown.candle.ts);
  const label = replayChartLabel(data.descriptor.pools.find((pool) => pool.pool_id === index.poolId)?.label ?? index.poolId);
  const indicators = index.indicators.filter((series) => series.firstFrame <= cursor);
  const levels = shown === undefined ? [] : replayLevelsAt(index, shown.candle.ts, cursor, selectedPositionId);
  const visualValue = visualSeries === null || shown === undefined ? null : replaySampleAt(visualSeries, shown.candle.ts, cursor)?.value;
  const period = Number(studyPeriod);
  const validPeriod = studyPeriod !== "" && Number.isInteger(period) && period >= 1 && period <= 500;
  const shownIndicators = indicators.filter((series) => !hiddenIndicators.has(series.id) && !removedIndicators.has(series.id));

  useEffect(() => {
    const restoreFocus = wasExpanded.current && !expanded;
    wasExpanded.current = expanded;
    if (!restoreFocus) return;
    // The chart host moves out of the dialog after its native focus restoration.
    const handle = requestAnimationFrame(() => expandButton.current?.focus());
    return () => cancelAnimationFrame(handle);
  }, [expanded]);

  useEffect(() => { input.current = { index, cursor, onInspect, onSelectEvent, window, initialBars, intervalSeconds: replayTimeframeSeconds(data.descriptor.base_timeframe) }; }, [index, cursor, onInspect, onSelectEvent, window, initialBars, data.descriptor.base_timeframe]);

  useEffect(() => {
    const element = host.current;
    if (element === null) return;
    const colours = readColours(element);
    const chart = createChart(element, {
      width: element.clientWidth, height: element.clientHeight,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" }, textColor: colours.muted,
        fontFamily: getComputedStyle(element).fontFamily, fontSize: 11, attributionLogo: true,
        panes: { separatorColor: colours.border, separatorHoverColor: colours.muted },
      },
      grid: { vertLines: { color: colours.border }, horzLines: { color: colours.border } },
      rightPriceScale: { borderVisible: false, scaleMargins: { top: 0.12, bottom: 0.22 } },
      timeScale: {
        borderVisible: false, timeVisible: true, secondsVisible: false, rightOffset: 0,
        fixLeftEdge: true, fixRightEdge: true, shiftVisibleRangeOnNewBar: false,
      },
      handleScroll: { mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false },
      handleScale: { mouseWheel: true, pinch: true, axisPressedMouseMove: { time: true, price: true } },
      crosshair: { mode: CrosshairMode.Normal, vertLine: { labelBackgroundColor: colours.surface }, horzLine: { labelBackgroundColor: colours.surface } },
      localization: { timeFormatter: (time: Time) => formatTimestamp(Number(time)) },
    });
    const candles = chart.addSeries(CandlestickSeries, {
      upColor: colours.pos, downColor: colours.neg, wickUpColor: colours.pos, wickDownColor: colours.neg,
      borderUpColor: colours.pos, borderDownColor: colours.neg, priceLineVisible: true, priceLineStyle: LineStyle.Dotted,
    });
    const closeLine = chart.addSeries(LineSeries, { color: colours.accent, lineWidth: 2, visible: false, priceLineVisible: false, lastPriceAnimation: LastPriceAnimationMode.Disabled });
    const closeArea = chart.addSeries(AreaSeries, {
      lineColor: colours.accent, topColor: translucent(colours.accent, 0.18), bottomColor: translucent(colours.accent, 0),
      lineWidth: 2, visible: false, priceLineVisible: false, lastPriceAnimation: LastPriceAnimationMode.Disabled,
    });
     const volume = chart.addSeries(HistogramSeries, {
       priceFormat: { type: "volume" }, lastValueVisible: false, priceLineVisible: false,
       priceScaleId: "volume",
     }, 0);
     chart.priceScale("volume").applyOptions({ scaleMargins: { top: 0.78, bottom: 0 } });
    const initialIndex = input.current.index;
    let layoutFrame = 0;
    const instance: ChartRuntime = {
      chart, candles, closeLine, closeArea, price: candles, mode: "candlestick", volume,
      markers: createSeriesMarkers(candles, [], { autoScale: true }), markerKey: "",
      colours, indicatorPalette: replayIndicatorPalette(initialIndex.indicators.map((series) => series.id)), lines: new Map(), axisLabels: new Map(), paneIndexes: new Map(),
      suppressedIndicators: new Set(),
      prices: initialIndex.candles.map((bar) => { const point = replayPricePoint(bar, "candlestick"); return { ...point, time: point.time as UTCTimestamp }; }),
      closes: initialIndex.candles.map((bar) => { const point = replayPricePoint(bar, "line"); return { ...point, time: point.time as UTCTimestamp }; }),
      volumes: initialIndex.candles.map(({ candle }) => ({ time: candle.ts as UTCTimestamp, value: candle.v, color: translucent(candle.c >= candle.o ? colours.pos : colours.neg, 0.28) })),
       cursor: -2, candleCount: 0, following: true, visibleBars: input.current.initialBars,
       intervalSeconds: input.current.intervalSeconds, annotationSources: [],
       updateAnnotations: () => {
         const width = element.clientWidth - chart.priceScale("right").width();
         const height = chart.panes()[0]?.getHeight() ?? element.clientHeight;
         const placed: ChartAnnotation[] = [];
         const candidates = instance.annotationSources.map((source) => {
           const x = chart.timeScale().timeToCoordinate(source.time as UTCTimestamp);
           const y = instance.price.priceToCoordinate(source.price);
           return { source, x, y };
         }).filter(({ x, y }) => x !== null && y !== null && x >= 0 && x <= width && y >= 0 && y <= height).slice(-12);
         for (const { source, x, y } of candidates) {
           if (x === null || y === null) continue;
           const left = Math.max(4, Math.min(width - 88, x - 42));
           let top = Math.max(4, Math.min(height - 40, y + (source.above ? -46 : 10)));
           for (let attempt = 0; attempt < 3 && placed.some((label) => Math.abs(label.left - left) < 86 && Math.abs(label.top - top) < 38); attempt += 1) {
             top = Math.max(4, Math.min(height - 40, top + (source.above ? -40 : 40)));
           }
           if (placed.some((label) => Math.abs(label.left - left) < 86 && Math.abs(label.top - top) < 36)) continue;
            placed.push({ ...source, left, top, anchorLeft: x, anchorTop: y });
         }
          setAnnotations((previous) => previous.length === placed.length && previous.every((label, at) => {
            const next = placed[at];
            return next !== undefined && label.id === next.id && label.label === next.label
              && label.colour === next.colour && label.left === next.left && label.top === next.top
              && label.anchorLeft === next.anchorLeft && label.anchorTop === next.anchorTop;
          }) ? previous : placed);
       },
      resize: () => {
        const width = Math.max(1, element.clientWidth);
        const height = Math.max(1, element.clientHeight);
        chart.resize(width, height);
         const panes = chart.panes();
         panes[0]?.setStretchFactor(Math.max(240, height - (panes.length - 1) * 88));
         for (const pane of panes.slice(1)) pane.setStretchFactor(88);
         cancelAnimationFrame(layoutFrame);
         layoutFrame = requestAnimationFrame(() => {
           const labels = [...instance.paneIndexes].map(([key, pane]) => ({ key, top: chart.panes().slice(0, pane).reduce((sum, item) => sum + item.getHeight(), 0) }));
           setPaneLabels((previous) => previous.length === labels.length && previous.every((item, at) => item.key === labels[at]?.key && item.top === labels[at]?.top) ? previous : labels);
           instance.updateAnnotations();
         });
        const current = input.current;
        instance.visibleBars = replayVisibleBars(width, current.window, instance.candleCount, current.initialBars);
         if (instance.following) follow(instance);
         instance.updateAnnotations();
      },
    };
    runtime.current = instance;
    const inspectPoint = (event: MouseEventParams<Time>, commit: boolean) => {
      const current = input.current;
      if (commit && typeof event.hoveredObjectId === "string" && replaySelectedEvent(current.index, current.cursor, event.hoveredObjectId) !== null) {
        current.onSelectEvent?.(event.hoveredObjectId);
        return;
      }
      const at = event.time === undefined ? undefined : current.index.timestampIndexes.get(Number(event.time));
      const bar = at === undefined ? undefined : current.index.candles[at];
      if (at === undefined || bar === undefined || bar.frameIndex > current.cursor) {
        if (!commit) setInspection(null);
        return;
      }
      const next: Inspection = { index: current.index, candleIndex: at, atCursor: commit ? bar.frameIndex : current.cursor, announcement: "",
        ...tooltipPosition(event.point ?? { x: 0, y: 0 }, { width: element.clientWidth, height: element.clientHeight }, 280) };
      setInspection((previous) => previous?.index === next.index && previous.candleIndex === next.candleIndex
        && previous.atCursor === next.atCursor && previous.left === next.left && previous.top === next.top
        && previous.announcement === next.announcement ? previous : next);
      if (commit) current.onInspect?.(bar.frameIndex);
    };
    const onCrosshair = (event: MouseEventParams<Time>) => {
      // Programmatic crosshairs mirror selection, not a new user inspection.
      if (event.sourceEvent !== undefined) inspectPoint(event, false);
    };
    const onClick = (event: MouseEventParams<Time>) => inspectPoint(event, true);
    const stopFollowing = () => { instance.following = false; setFollowing(false); };
    chart.subscribeCrosshairMove(onCrosshair);
    chart.subscribeClick(onClick);
    chart.timeScale().subscribeVisibleLogicalRangeChange(instance.updateAnnotations);
    element.addEventListener("pointerdown", stopFollowing);
    element.addEventListener("wheel", stopFollowing, { passive: true });
    const resize = new ResizeObserver(instance.resize);
    resize.observe(element);
    instance.resize();
    return () => {
      cancelAnimationFrame(layoutFrame);
      resize.disconnect();
      element.removeEventListener("pointerdown", stopFollowing);
      element.removeEventListener("wheel", stopFollowing);
      chart.unsubscribeCrosshairMove(onCrosshair);
      chart.unsubscribeClick(onClick);
      chart.timeScale().unsubscribeVisibleLogicalRangeChange(instance.updateAnnotations);
      instance.markers.detach();
      chart.remove();
      runtime.current = null;
    };
  }, []);

  useEffect(() => {
    const instance = runtime.current;
    if (instance === null) return;
    instance.visibleBars = replayVisibleBars(host.current?.clientWidth ?? 0, window, reachedReplayCandleCount(index, cursor), initialBars);
    paint(instance, index, cursor);
    if (instance.following) follow(instance);
  }, [index, cursor, window, initialBars]);

  useEffect(() => {
    const instance = runtime.current;
    if (instance !== null) present(instance, index, cursor, {
      mode, hiddenMarkers, hiddenIndicators, removedIndicators, selectedEventId, selectedPositionId, timestamp: shown?.candle.ts,
    });
  }, [index, cursor, mode, hiddenMarkers, hiddenIndicators, removedIndicators, selectedEventId, selectedPositionId, shown?.candle.ts]);

  useEffect(() => {
    const instance = runtime.current;
    if (instance === null || selectedEvent === null) return;
    const range = replayFocusRange(count, selectedEvent.candleIndex, instance.visibleBars);
    const bar = index.candles[selectedEvent.candleIndex];
    if (range !== null) instance.chart.timeScale().setVisibleLogicalRange(range);
    if (bar !== undefined) instance.chart.setCrosshairPosition(bar.candle.c, bar.candle.ts as UTCTimestamp, instance.price);
  }, [selectedEvent, count, index, mode]);

  useEffect(() => {
    const instance = runtime.current;
    const inspectionIndex = inspection?.index;
    const inspectionCandleIndex = inspection?.candleIndex;
    const bar = inspectionIndex === index && inspectionCandleIndex !== undefined ? index.candles[inspectionCandleIndex] : undefined;
    if (instance === null || inspectionCandleIndex === undefined || bar === undefined || bar.frameIndex > cursor || inspectionCandleIndex >= count) return;
    instance.chart.setCrosshairPosition(bar.candle.c, bar.candle.ts as UTCTimestamp, instance.price);
    const x = instance.chart.timeScale().timeToCoordinate(bar.candle.ts as UTCTimestamp);
    const y = instance.price.priceToCoordinate(bar.candle.c);
    if (x === null || y === null) return;
    const { left, top } = tooltipPosition({ x, y }, { width: host.current?.clientWidth ?? 320, height: host.current?.clientHeight ?? 320 }, 280);
    setInspection((previous) => previous?.index !== index || previous.candleIndex !== inspectionCandleIndex
      || (previous.left === left && previous.top === top) ? previous : { ...previous, left, top });
  }, [inspection?.index, inspection?.candleIndex, index, cursor, count, mode]);

  useEffect(() => {
    const instance = runtime.current;
    if (instance === null) return;
    for (const id of instance.lines.keys()) {
      if (id.startsWith("visual:") && id !== visualSeries?.id) {
        removeLine(instance, id);
      }
    }
    if (visualSeries !== null) {
      paintLine(instance, visualSeries, cursor, false);
    }
  }, [visualSeries, cursor]);

  function onKeyDown(event: React.KeyboardEvent<HTMLDivElement>): void {
    if (event.target !== event.currentTarget || event.ctrlKey || event.altKey || event.metaKey) return;
    if (event.key === "Escape") return;
    if (count === 0) return;
    if (event.code === "Space") {
      if (onTogglePlayback === undefined) return;
      event.preventDefault();
      event.stopPropagation();
      onTogglePlayback();
      return;
    }
    const next = event.key === "Home" ? 0 : event.key === "End" ? count - 1
      : event.key === "ArrowLeft" ? Math.max(0, selectedIndex - 1)
        : event.key === "ArrowRight" ? Math.min(index.candles.length - 1, selectedIndex + 1) : null;
    if (next === null) return;
    event.preventDefault(); event.stopPropagation();
    const bar = index.candles[next];
    const instance = runtime.current;
    if (bar === undefined || instance === null) return;
    instance.following = false; setFollowing(false);
    if (bar.frameIndex <= cursor) instance.chart.setCrosshairPosition(bar.candle.c, bar.candle.ts as UTCTimestamp, instance.price);
    const range = instance.chart.timeScale().getVisibleLogicalRange();
    if (range !== null && (next < range.from || next > range.to)) {
      const focusRange = replayFocusRange(count, next, range.to - range.from);
      if (focusRange !== null) instance.chart.timeScale().setVisibleLogicalRange(focusRange);
    }
    const { o, h, l, c, v, ts } = bar.candle;
    setInspection({ index, candleIndex: next, atCursor: bar.frameIndex,
      ...tooltipPosition({ x: instance.chart.timeScale().timeToCoordinate(ts as UTCTimestamp) ?? 0, y: instance.price.priceToCoordinate(c) ?? 0 }, { width: host.current?.clientWidth ?? 320, height: host.current?.clientHeight ?? 320 }, 280),
      announcement: `${formatTimestamp(ts)}. Open ${formatPrice(o)}, high ${formatPrice(h)}, low ${formatPrice(l)}, close ${formatPrice(c)}, volume ${formatCompact(v)}.` });
    onInspect?.(bar.frameIndex);
  }

  function toggleMember<T>(values: ReadonlySet<T>, value: T): ReadonlySet<T> {
    const next = new Set(values);
    if (next.has(value)) next.delete(value); else next.add(value);
    return next;
  }

  function changeWindow(next: ReplayChartWindow): void {
    setWindow(next);
    const instance = runtime.current;
    if (instance === null) return;
    instance.visibleBars = replayVisibleBars(host.current?.clientWidth ?? 0, next, count, initialBars);
    if (instance.following) follow(instance);
    else {
      const visible = instance.chart.timeScale().getVisibleLogicalRange();
      const centre = visible === null ? selectedIndex : Math.max(0, Math.min(count - 1, Math.floor((visible.from + visible.to) / 2)));
      const range = replayFocusRange(count, centre, instance.visibleBars);
      if (range !== null) instance.chart.timeScale().setVisibleLogicalRange(range);
    }
  }

  function resetView(): void {
    setWindow("auto");
    setInspection(null);
    setFollowing(true);
    const instance = runtime.current;
    if (instance === null) return;
    instance.following = true;
    instance.visibleBars = replayVisibleBars(host.current?.clientWidth ?? 0, "auto", count, initialBars);
    instance.price.priceScale().applyOptions({ autoScale: true });
    instance.chart.clearCrosshairPosition();
    follow(instance);
  }

  function zoom(factor: number): void {
    const instance = runtime.current;
    if (instance === null || count === 0) return;
    const current = instance.chart.timeScale().getVisibleLogicalRange();
    const centre = current === null ? count - 1 : Math.max(0, Math.min(count - 1, Math.floor((current.from + current.to) / 2)));
    const bars = Math.max(1, Math.min(count, (current === null ? instance.visibleBars : current.to - current.from) * factor));
    const range = replayFocusRange(count, centre, bars);
    if (range === null) return;
    instance.following = false;
    setFollowing(false);
    instance.chart.timeScale().setVisibleLogicalRange(range);
  }

  return (
    <div className="min-w-0" data-testid="replay-chart" data-cursor={cursor} data-candle-count={count} data-chart-mode={mode} data-chart-window={window}
      data-marker-count={markerCounts.total} data-entry-marker-count={markerCounts.entry} data-exit-marker-count={markerCounts.exit}
      data-liquidation-marker-count={markerCounts.liquidation} data-refusal-marker-count={markerCounts.refusal} data-reduced-motion={reducedMotion}
      onKeyDownCapture={(event) => {
        if (event.key !== "Escape" || inspection === null) return;
        event.preventDefault(); event.stopPropagation();
        setInspection(null); runtime.current?.chart.clearCrosshairPosition();
      }}>
      <div className="flex min-h-12 flex-wrap items-center gap-x-3 gap-y-1 border-b border-line px-3 py-1 sm:gap-x-2" data-testid="replay-chart-toolbar">
        <div className="mr-auto flex min-w-0 max-w-full items-center gap-2">
          <SolanaMark size={20} />
          {onPoolChange !== undefined && data.descriptor.pools.length > 1 ? <select aria-label="Replay market" value={index.poolId}
            onChange={(event) => onPoolChange(event.target.value)} title={label}
            className="h-10 max-w-48 min-w-0 rounded-md bg-transparent text-xs font-semibold text-ink focus-visible:ring-2 focus-visible:ring-accent sm:h-8">
            {data.descriptor.pools.map((pool) => <option key={pool.pool_id} value={pool.pool_id}>{replayChartLabel(pool.label ?? pool.pool_id, 64)}</option>)}
          </select> : <span title={label} className="max-w-48 truncate text-xs font-semibold text-ink">{label}</span>}
          <span className="shrink-0 text-xs text-ink">· {data.descriptor.base_timeframe}</span>
        </div>
        <div role="group" aria-label="Chart type" className="flex shrink-0 items-center gap-2 sm:gap-1">
          {([{ value: "candlestick", label: "Candlestick", icon: ChartCandlestickIcon }, { value: "line", label: "Line", icon: ChartLineIcon }, { value: "area", label: "Area", icon: ChartAreaIcon }] as const).map((option) => <button key={option.value} type="button" aria-pressed={mode === option.value}
            className={`${TOOL} ${mode === option.value ? "border-accent bg-accent text-accent-ink hover:bg-accent" : "bg-transparent"}`}
            onClick={() => setMode(option.value)}><HugeiconsIcon icon={option.icon} size={14} aria-hidden />{option.label}</button>)}
        </div>
        <ChartPopover title="Indicators" icon={FunctionIcon} testId="replay-chart-display">
          <div className="space-y-4">
            <div className="space-y-2">
              <h4 className="text-xs font-semibold text-ink">Recorded indicators</h4>
              {indicators.length === 0 ? <p className="text-xs leading-5 text-muted">No indicator samples recorded by this close. Advance the replay to inspect later evidence.</p> : null}
              {indicators.filter((series) => !removedIndicators.has(series.id)).map((series) => {
                const sample = shown === undefined ? null : replaySampleAt(series, shown.candle.ts, cursor);
                return <div key={series.id} className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-2 text-xs">
                  <div className="min-w-0 basis-full"><p className="break-words text-muted">{series.label}</p><p className="tnum mt-1 text-ink">{sample?.value == null ? "Unavailable on this candle" : formatNumber(sample.value, 4)}</p></div>
                  <button type="button" aria-pressed={!hiddenIndicators.has(series.id)} aria-label={`${hiddenIndicators.has(series.id) ? "Show" : "Hide"} ${series.label}`} className={CONTROL}
                    onClick={() => setHiddenIndicators((previous) => toggleMember(previous, series.id))}>{hiddenIndicators.has(series.id) ? "Show" : "Hide"}</button>
                  <button type="button" aria-label={`Remove ${series.label} from chart`} className={CONTROL}
                    onClick={() => setRemovedIndicators((previous) => new Set([...previous, series.id]))}>Remove</button>
                </div>;
              })}
              {indicators.filter((series) => removedIndicators.has(series.id)).map((series) => <button key={series.id} type="button" className={`${CONTROL} max-w-full break-words py-2 text-left`}
                onClick={() => {
                  setRemovedIndicators((previous) => { const next = new Set(previous); next.delete(series.id); return next; });
                  setHiddenIndicators((previous) => { const next = new Set(previous); next.delete(series.id); return next; });
                }}>Restore {series.label}</button>)}
            </div>
            <form className="space-y-2 border-t border-line pt-3" onSubmit={(event) => { event.preventDefault(); if (validPeriod) setVisual({ kind: studyKind, period }); }}>
              <h4 className="text-xs font-semibold text-ink">Visual-only indicator</h4>
              <p className="text-xs leading-5 text-muted">A chart aid, not strategy evidence. Uses {data.descriptor.base_timeframe} closes only. Gaps restart warm-up. Run results never change.</p>
              <div className="flex flex-wrap items-end gap-2">
                <label className="flex min-w-0 max-w-full flex-col gap-1 text-xs text-muted">Indicator
                  <select className={`${CONTROL} max-w-full`} value={studyKind} onChange={(event) => setStudyKind(event.target.value as ReplayVisualIndicator)}>
                    <option value="ema">Exponential moving average</option><option value="sma">Simple moving average</option><option value="rsi">Relative strength index</option>
                  </select>
                </label>
                <label className="flex flex-col gap-1 text-xs text-muted">Period (1–500)
                  <input type="number" name="visual-period" autoComplete="off" inputMode="numeric" min={1} max={500} step={1} value={studyPeriod}
                    onChange={(event) => setStudyPeriod(event.target.value)} aria-invalid={!validPeriod} className={`${CONTROL} w-28`} />
                </label>
                <button type="submit" disabled={!validPeriod} className={CONTROL}>{visual === null ? "Add visual indicator" : "Apply visual settings"}</button>
                {visual === null ? null : <button type="button" className={CONTROL} onClick={() => setVisual(null)}>Remove visual indicator</button>}
              </div>
              {validPeriod ? null : <p className="text-xs text-warn">Use a whole number from 1 to 500.</p>}
            </form>
          </div>
        </ChartPopover>
        <ChartPopover title="Events" icon={Calendar03Icon}>
          <fieldset><legend className="text-xs font-semibold text-ink">Event markers</legend>
            <div className="mt-1 space-y-1">
              {MARKER_CATEGORIES.map(({ kind, label: category }) => <label key={kind} className="flex min-h-11 cursor-pointer items-center gap-2 text-xs text-muted">
                <input type="checkbox" checked={!hiddenMarkers.has(kind)} onChange={() => setHiddenMarkers((previous) => toggleMember(previous, kind))} className="h-4 w-4 accent-accent focus-visible:ring-2 focus-visible:ring-accent" />{category}
              </label>)}
            </div>
            <p className="mt-2 text-xs leading-5 text-muted">Arrows mark entry fills; circles mark exits or true signals. Squares mark pending, refused or liquidated events. Callouts use recorded fill prices, never candle closes. Select an event for its evidence.</p>
          </fieldset>
          <button type="button" aria-pressed={following} disabled={count === 0} className={`${CONTROL} mt-3 w-full`}
            onClick={() => {
              const instance = runtime.current;
              if (instance === null) return;
              instance.following = !instance.following; setFollowing(instance.following);
              if (instance.following) { setInspection(null); instance.chart.clearCrosshairPosition(); follow(instance); }
            }}>{following ? "Following replay" : "Jump to latest"}</button>
        </ChartPopover>
        <div className="flex shrink-0 items-center gap-1 rounded-md border border-line p-0.5">
          <span title={`Recorded ${data.descriptor.base_timeframe} candles. Display settings cannot change the run's base timeframe.`} tabIndex={0}
            className="tnum flex h-9 items-center rounded bg-accent px-2 text-[11px] font-semibold text-accent-ink focus-visible:ring-2 focus-visible:ring-accent sm:h-7">{data.descriptor.base_timeframe}<span className="sr-only"> recorded timeframe, fixed</span></span>
          <label className="sr-only" htmlFor={`${hintId}-density`}>Visible history</label>
          <select id={`${hintId}-density`} aria-label="Visible history" value={window} title="Chart density, not candle timeframe"
            onChange={(event) => changeWindow(event.target.value as ReplayChartWindow)}
            className="h-10 max-w-24 rounded bg-transparent px-1 text-[11px] text-muted focus-visible:ring-2 focus-visible:ring-accent sm:h-7">
            <option value="auto">Auto</option><option value="30">30 bars</option><option value="60">60 bars</option>
            <option value="120">120 bars</option><option value="240">240 bars</option><option value="all">All reached</option>
          </select>
        </div>
        <div className="flex shrink-0 items-center gap-2 sm:gap-1" role="group" aria-label="Chart viewport">
          <button type="button" aria-label="Zoom out" title="Zoom out" disabled={count < 2} className={`${TOOL} w-10 px-0 sm:w-8`} onClick={() => zoom(1.4)}><HugeiconsIcon icon={MinusSignIcon} size={15} aria-hidden /></button>
          <button type="button" aria-label="Zoom in" title="Zoom in" disabled={count < 2} className={`${TOOL} w-10 px-0 sm:w-8`} onClick={() => zoom(1 / 1.4)}><HugeiconsIcon icon={Add01Icon} size={15} aria-hidden /></button>
          <button type="button" aria-label="Reset chart view" title="Reset view and follow replay" disabled={count === 0} className={`${TOOL} w-10 px-0 sm:w-8`} onClick={resetView}><HugeiconsIcon icon={RefreshIcon} size={15} aria-hidden /></button>
          {following ? null : <button type="button" className={`${TOOL} h-10 px-2 sm:h-8`} onClick={resetView}>Jump to latest</button>}
          {onExpand === undefined ? null : <button ref={expandButton} type="button" aria-label="Expand chart" title="Expand chart" className={`${TOOL} w-10 px-0 sm:w-8`} onClick={onExpand}><HugeiconsIcon icon={Maximize01Icon} size={15} aria-hidden /></button>}
        </div>
      </div>
      <div data-testid="replay-ohlcv" className="px-3 pt-1">
        <OhlcvLegend readout={readCandle(shown?.candle)} label={label} timeframe={data.descriptor.base_timeframe} density="compact" />
      </div>
      <div data-testid="replay-indicator-legend" className="tnum scroll-slim flex min-h-6 max-h-14 flex-wrap items-center gap-x-4 gap-y-0.5 overflow-y-auto px-3 pb-1 text-[10px] leading-4 text-muted">
        {shownIndicators.filter((series) => series.pane !== "oscillator").map((series) => {
          const sample = shown === undefined ? null : replaySampleAt(series, shown.candle.ts, cursor);
          return <span key={series.id} className="inline-flex max-w-full items-center gap-1.5" title={series.label}>
            <span aria-hidden className="size-2 shrink-0 rounded-full" style={{ backgroundColor: INDICATOR_COLOURS[indicatorPalette.get(series.id) ?? 0] }} />
            <span className="truncate">{replayIndicatorShortLabel(series.label)}</span><span className="shrink-0 text-ink">{sample?.value == null ? "Unavailable" : formatNumber(sample.value, 2)}</span>
          </span>;
        })}
        {visualSeries === null || visualSeries.pane === "oscillator" ? null : <span className="inline-flex max-w-full items-center gap-1.5 text-info" title={visualSeries.label}><span aria-hidden className="size-2 shrink-0 rounded-full bg-info" />{replayIndicatorShortLabel(visualSeries.label)} <span className="text-ink">{visualValue == null ? "Unavailable" : formatNumber(visualValue, 2)}</span></span>}
        {shownIndicators.length === 0 && visualSeries === null ? <span>No recorded indicators at this close</span> : null}
      </div>
      <div className="relative" data-testid="replay-price-pane">
        <div ref={host} tabIndex={0} role="group" aria-roledescription={`${mode} chart`} aria-label="Replay price, volume, recorded indicators and reached execution markers"
          aria-describedby={hintId} onKeyDown={onKeyDown} onBlur={() => setInspection(null)}
          className="h-[min(46dvh,320px)] min-h-[260px] w-full min-w-0 focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent sm:h-[320px]"
          style={expanded ? { height: "max(360px, calc(100dvh - 460px))" } : paneLabels.length > 0 ? { height: 320 + paneLabels.length * 88 } : undefined} />
        {paneLabels.map((pane) => {
          const members = [...shownIndicators, ...(visualSeries === null ? [] : [visualSeries])].filter((series) => series.paneKey === pane.key);
          if (members.length === 0) return null;
          return <div key={pane.key} data-testid="replay-pane-legend" className="pointer-events-none absolute left-3 right-16 z-10 bg-surface/95 py-1" style={{ top: pane.top + 2 }}>
            <IndicatorLegend label={replayIndicatorShortLabel(members[0]?.label ?? "Indicator")} values={members.map((series) => {
              const sample = shown === undefined ? null : replaySampleAt(series, shown.candle.ts, cursor);
              return { id: series.id, label: replayIndicatorShortLabel(series.label), value: sample?.value == null ? "Unavailable" : formatNumber(sample.value, 2), colour: series.id.startsWith("visual:") ? "var(--info)" : INDICATOR_COLOURS[indicatorPalette.get(series.id) ?? 0] };
            })} />
          </div>;
        })}
        <svg aria-hidden="true" className="pointer-events-none absolute inset-0 z-[9] h-full w-full overflow-hidden">
          {annotations.map((annotation) => <g key={`${annotation.id}-leader`}>
            <line x1={annotation.anchorLeft} y1={annotation.anchorTop} x2={annotation.left + 42} y2={annotation.top + (annotation.above ? 40 : 0)} stroke={annotation.colour} strokeOpacity="0.55" />
            <circle cx={annotation.anchorLeft} cy={annotation.anchorTop} r="2.5" fill="var(--bg)" stroke={annotation.colour} strokeWidth="1.5" />
          </g>)}
        </svg>
        <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-label="Reached execution callouts">
          {annotations.map((annotation) => <div key={annotation.id} data-testid={annotation.eventId === undefined ? "replay-level-callout" : "replay-fill-callout"}
            className="tnum absolute z-10 w-[84px] rounded-md border bg-surface/95 px-1 py-0.5 text-center text-[10px] font-semibold leading-3"
            style={{ left: annotation.left, top: annotation.top, borderColor: annotation.colour, color: annotation.colour }}>
            {annotation.eventId === undefined || onSelectEvent === undefined ? <><span className="block">{annotation.label}</span><span>${formatPrice(annotation.price)}</span></> : <button type="button" title="Select this recorded fill" aria-label={`${annotation.label} fill at $${formatPrice(annotation.price)}. Select event.`}
              className="pointer-events-auto block min-h-10 w-full rounded-sm focus-visible:ring-2 focus-visible:ring-accent sm:min-h-0"
              onClick={() => { if (annotation.eventId !== undefined) onSelectEvent(annotation.eventId); }}><span className="block">{annotation.label}</span><span>${formatPrice(annotation.price)}</span></button>}
          </div>)}
        </div>
        {selected === null || shown === undefined || selected.left === undefined || selected.top === undefined ? null : <div aria-hidden data-testid="replay-candle-tooltip"
          className="pointer-events-none absolute z-20 max-h-[min(320px,80%)] w-[220px] overflow-auto rounded-input border border-line-strong bg-surface-2/95 px-3 py-2 text-[10px] leading-4 shadow-lg"
          style={{ left: selected.left, top: selected.top }}>
          <p className="tnum mb-1 text-ink">{formatTimestamp(shown.candle.ts)} UTC</p>
          <dl className="tnum space-y-0.5">
            {([["Open", shown.candle.o], ["High", shown.candle.h], ["Low", shown.candle.l], ["Close", shown.candle.c], ["Volume", shown.candle.v]] as const).map(([name, value]) => <div key={name} className="flex justify-between gap-3"><dt className="text-muted">{name}</dt><dd className="text-ink">{name === "Volume" ? formatNumber(value, 2) : `$${formatPrice(value)}`}</dd></div>)}
          </dl>
          {shownIndicators.length === 0 ? null : <dl className="mt-2 space-y-0.5 border-t border-line pt-1.5">
            {shownIndicators.map((series) => {
              const sample = replaySampleAt(series, shown.candle.ts, cursor);
              return <div key={series.id} className="flex justify-between gap-3"><dt className="min-w-0 truncate text-muted">{replayIndicatorShortLabel(series.label)}</dt><dd className="tnum shrink-0 text-ink">{sample?.value == null ? "Unavailable" : formatNumber(sample.value, 4)}</dd></div>;
            })}
          </dl>}
          {candleEvents.length === 0 ? null : <ul className="mt-2 space-y-1 border-t border-line pt-1.5">
            {candleEvents.map((event) => <li key={event.id} className="break-words text-muted">{event.text}</li>)}
          </ul>}
        </div>}
        {count > 0 ? null : <p className="pointer-events-none absolute inset-x-4 top-12 text-center text-sm text-muted">Advance the replay or select another pool to inspect a recorded candle.</p>}
      </div>
      {levels.length === 0 ? null : <dl className="sr-only" data-testid="replay-level-legend">
        {levels.map((series) => {
          const sample = shown === undefined ? null : replaySampleAt(series, shown.candle.ts, cursor);
          return sample?.value == null ? null : <div key={series.id}><dt>{series.label}</dt><dd>${formatPrice(sample.value)}</dd></div>;
        })}
      </dl>}
      <p id={hintId} className="sr-only">Drag to pan, wheel or pinch to zoom. The recorded {data.descriptor.base_timeframe} timeframe is fixed; visible history changes density only. Indicator lines connect only consecutive recorded values; gaps are unavailable. Line and area show recorded closes. Volume occupies the bottom of the price pane. Click a candle or use Left/Right, Home/End to inspect and seek. Click a marker to select its event. Escape clears inspection before closing the expanded chart. The candle data table below provides the same recorded values.</p>
      <p className="sr-only" aria-live="polite" aria-atomic="true">{selected?.announcement ?? ""}</p>
    </div>
  );
}
