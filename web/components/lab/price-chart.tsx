"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import {
  CandlestickSeries,
  ColorType,
  CrosshairMode,
  HistogramSeries,
  LineSeries,
  LineStyle,
  createChart,
  createSeriesMarkers,
  type CandlestickData,
  type HistogramData,
  type IChartApi,
  type IPriceLine,
  type ISeriesApi,
  type ISeriesMarkersPluginApi,
  type LineData,
  type SeriesMarker,
  type SeriesType,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";

import type { LiquidationEvent, Trade } from "@/lib/contract";
import { oscillatorGuides, tooltipPosition, type PriceCandle as ChartCandle } from "@/lib/charts/presentation";
import { CandleTooltip } from "@/components/charts/candle-tooltip";
import { IndicatorLegend } from "@/components/charts/indicator-legend";
import { DrawingStudio } from "@/components/charts/drawing-studio";
import { ResearchOverlayLayer } from "@/components/charts/research-overlay-layer";
import { commitDrawings, createDrawing, EMPTY_DRAWINGS, MAX_DRAWINGS, redoDrawing, undoDrawing,
  type ChartDrawing, type DrawingHistory, type DrawingPoint, type DrawingTool } from "@/lib/charts/drawings";
import type { ResearchOverlay } from "@/lib/charts/research-overlays";
import { chartLineStyle } from "@/lib/charts/series-style";
import { useSeriesTheme } from "@/lib/charts/use-series-theme";
import { bindChartTypography } from "@/lib/charts/typography";
import { bandFillPrimitive, bandSegments } from "@/lib/charts/band-fill";
import { historyLogicalRange, snapToBucket } from "@/lib/lab/candles";
import type { IndicatorGroup } from "@/lib/indicators/build";
import { valueAt } from "@/lib/indicators/build";
import type { ValueFormat } from "@/lib/indicators/catalogue";
import {
  formatCompact,
  formatPercent,
  formatPrice,
  formatShortTimestamp,
} from "@/lib/format";
import {
  formatSignedChange,
  readCandle,
  type OhlcvDensity,
} from "@/lib/lab/ohlcv";
import type { TradeLevel } from "@/lib/lab/annotations";
import { layoutCallouts } from "@/lib/lab/chart-presentation";

import { OhlcvLegend } from "./ohlcv-legend";

const GRID = "rgba(255,255,255,0.03)";
const RIGHT_OFFSET = 3;
const PAGE_TRIGGER_BARS = 24;

const DEFAULT_HEIGHT = "h-[360px]";

interface ChartPalette {
  pos: string;
  neg: string;
  warn: string;
  accent: string;
  muted: string;
}

const FALLBACK_PALETTE: ChartPalette = {
  pos: "#45e08c",
  neg: "#ff6172",
  warn: "#f6c453",
  accent: "#a9ef4a",
  muted: "#93a89b",
};

function readPalette(element: HTMLElement): ChartPalette {
  const styles = getComputedStyle(element);
  const read = (name: string, fallback: string) => styles.getPropertyValue(name).trim() || fallback;
  return {
    pos: read("--pos", FALLBACK_PALETTE.pos),
    neg: read("--neg", FALLBACK_PALETTE.neg),
    warn: read("--warn", FALLBACK_PALETTE.warn),
    accent: read("--accent", FALLBACK_PALETTE.accent),
    muted: read("--muted", FALLBACK_PALETTE.muted),
  };
}

function withAlpha(color: string, alpha: number): string {
  const hex = color.replace(/^#/, "");
  const expanded = hex.length === 3 ? [...hex].map((digit) => `${digit}${digit}`).join("") : hex;
  if (!/^[\da-f]{6}$/i.test(expanded)) return color;
  const red = Number.parseInt(expanded.slice(0, 2), 16);
  const green = Number.parseInt(expanded.slice(2, 4), 16);
  const blue = Number.parseInt(expanded.slice(4, 6), 16);
  return `rgba(${red}, ${green}, ${blue}, ${alpha})`;
}

function levelColour(key: TradeLevel["key"], palette: ChartPalette): string {
  switch (key) {
    case "entry":
      return palette.accent;
    case "stop":
      return palette.neg;
    case "target":
      return palette.pos;
    case "liquidation":
      return palette.warn;
  }
}

interface PriceChartProps {
  candles: readonly ChartCandle[];
  bucketSeconds: number;
  /** Pool and timeframe identity. A change re-frames the viewport. */
  frameKey: string;
  followReachedTail?: boolean;
  trades: readonly Trade[];
  liquidations: readonly LiquidationEvent[];
  /** Entry, stop, target and liquidation lines for one executed trade. */
  levels?: readonly TradeLevel[];
  showEvents: boolean;
  /** Small previews identify fills with shapes and put exact prices on the level lines. */
  markerShapesOnly?: boolean;
  precision: number;
  label: string;
  timeframeLabel: string;
  density?: OhlcvDensity;
  onDensityChange?: (density: OhlcvDensity) => void;
  groups: readonly IndicatorGroup[];
  loadingOlder: boolean;
  hasMore: boolean;
  olderError: string | null;
  onLoadOlder: () => void;
  initialBars: number;
  /** Hides the interaction hint, for the small preview on the Universe rail. */
  compact?: boolean;
  /** Host height. The rail and the lab need different heights. */
  heightClass?: string;
  volumeAvailable?: boolean;
  /** Reached-only detector records, drawn above the price pane. Never derived here. */
  researchOverlays?: readonly ResearchOverlay[];
  /** Hides the manual drawing studio on the synthetic workspace. */
  hideManualTools?: boolean;
  bandFill?: boolean;
}

interface Hover {
  ts: number;
  left: number;
  top: number;
}

interface FillLabel {
  id: string;
  kind: "entry" | "positive-exit" | "negative-exit" | "liquidation";
  text: string;
  ts: number;
  left: number;
  top: number;
}

const EXIT_LABEL: Record<string, string> = {
  signal: "Exit",
  stopLoss: "Stop",
  takeProfit: "Target",
  trailingStop: "Trail",
  maxHold: "Max hold",
  poolEnded: "Pool ended",
  liquidation: "Liquidated",
};

type AnySeries = ISeriesApi<SeriesType>;

function nearestIndexAtOrBefore(candles: readonly ChartCandle[], ts: number): number {
  let low = 0;
  let high = candles.length - 1;
  let found = 0;
  while (low <= high) {
    const middle = (low + high) >> 1;
    const candle = candles[middle] as ChartCandle;
    if (candle.ts <= ts) {
      found = middle;
      low = middle + 1;
    } else {
      high = middle - 1;
    }
  }
  return found;
}

function markerTime(ts: number, bucketSeconds: number, known: ReadonlySet<number>): UTCTimestamp | null {
  const snapped = snapToBucket(ts, bucketSeconds);
  if (known.has(snapped)) return snapped as UTCTimestamp;
  // A gap bar has no marker target. Snap backwards to the last bar that exists
  // rather than dropping a real execution off the chart.
  return null;
}

function buildMarkers(
  candles: readonly ChartCandle[],
  bucketSeconds: number,
  trades: readonly Trade[],
  liquidations: readonly LiquidationEvent[],
  palette: ChartPalette,
): SeriesMarker<Time>[] {
  const known = new Set(candles.map((candle) => candle.ts));
  const markers: SeriesMarker<Time>[] = [];
  const times = candles.map((candle) => candle.ts);

  const snapBack = (ts: number): UTCTimestamp | null => {
    const direct = markerTime(ts, bucketSeconds, known);
    if (direct !== null) return direct;
    const snapped = snapToBucket(ts, bucketSeconds);
    const first = times[0];
    // A trade that exited before the loaded window has no honest place on this
    // chart. Snapping it to the oldest bar would move a real fill in time.
    if (first === undefined || snapped < first) return null;
    const index = nearestIndexAtOrBefore(candles, snapped);
    const fallback = times[index];
    return fallback === undefined ? null : (fallback as UTCTimestamp);
  };

  for (const trade of trades) {
    const entry = snapBack(trade.entry_ts);
    if (entry !== null) {
      const long = trade.side === "long";
      markers.push({
        time: entry,
        position: long ? "belowBar" : "aboveBar",
        shape: long ? "arrowUp" : "arrowDown",
        color: long ? palette.pos : palette.neg,
        text: `${long ? "Long" : "Short"} ${formatPrice(trade.entry_price)}`,
        size: 1,
      });
    }

    const exit = snapBack(trade.exit_ts);
    if (exit !== null) {
      const long = trade.side === "long";
      const liquidated = trade.exit_reason === "liquidation";
      const colour = liquidated ? palette.warn : trade.pnl_usd >= 0 ? palette.pos : palette.neg;
      markers.push({
        time: exit,
        position: long ? "aboveBar" : "belowBar",
        shape: liquidated ? "square" : "circle",
        color: colour,
        text: `${EXIT_LABEL[trade.exit_reason] ?? trade.exit_reason} ${formatPrice(trade.exit_price)}`,
        size: 1,
      });
    }
  }

  for (const event of liquidations) {
    const time = snapBack(event.ts);
    if (time === null) continue;
    markers.push({
      time,
      position: "aboveBar",
      shape: "square",
      color: palette.warn,
      text: `Liquidation ${formatPrice(event.price)}`,
      size: 1,
    });
  }

  return markers.sort((a, b) => Number(a.time) - Number(b.time));
}

function priceFormatFor(format: ValueFormat, precision: number) {
  switch (format) {
    case "volume":
      return { type: "volume" as const };
    case "price":
      return { type: "price" as const, precision, minMove: 10 ** -precision };
    case "percent":
      return {
        type: "custom" as const,
        formatter: (value: number) => `${(value * 100).toFixed(2)}%`,
        minMove: 0.0001,
      };
    case "percentPoints":
      return {
        type: "custom" as const,
        formatter: (value: number) => `${value.toFixed(2)}%`,
        minMove: 0.01,
      };
    case "ratio":
      return {
        type: "custom" as const,
        formatter: (value: number) => `${value.toFixed(2)}x`,
        minMove: 0.01,
      };
    case "plain":
      return {
        type: "custom" as const,
        formatter: (value: number) => value.toFixed(2),
        minMove: 0.01,
      };
  }
}

function formatLegendValue(format: ValueFormat, value: number | null, precision: number): string {
  if (value === null) return "—";
  switch (format) {
    case "price":
      return formatPrice(value);
    case "volume":
      return formatCompact(value);
    case "percent":
      return `${(value * 100).toFixed(2)}%`;
    case "percentPoints":
      return `${value.toFixed(2)}%`;
    case "ratio":
      return `${value.toFixed(2)}x`;
    case "plain":
      return value.toFixed(value >= 100 ? 1 : 2);
  }
}

export function PriceChart({
  candles,
  bucketSeconds,
  frameKey,
  followReachedTail = false,
  trades,
  liquidations,
  levels = [],
  showEvents,
  markerShapesOnly = false,
  precision,
  label,
  timeframeLabel,
  density = "compact",
  onDensityChange,
  groups: inputGroups,
  loadingOlder,
  hasMore,
  olderError,
  onLoadOlder,
  initialBars,
  compact = false,
  heightClass = DEFAULT_HEIGHT,
  volumeAvailable = true,
  researchOverlays,
  hideManualTools = false,
  bandFill = false,
}: PriceChartProps) {
  const host = useRef<HTMLDivElement | null>(null);
  const seriesTheme = useSeriesTheme(host);
  const groups = useMemo(() => inputGroups.map((group) => ({ ...group,
    lines: group.lines.map((line) => ({ ...line, ...chartLineStyle(line, seriesTheme) })),
  })), [inputGroups, seriesTheme]);
  const chartRef = useRef<IChartApi | null>(null);
  const priceRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volumeRef = useRef<ISeriesApi<"Histogram"> | null>(null);
  const markersRef = useRef<ISeriesMarkersPluginApi<Time> | null>(null);
  const levelRef = useRef<IPriceLine[]>([]);
  const indicatorRef = useRef<AnySeries[]>([]);
  const initialised = useRef(false);
  const frameRef = useRef<string | null>(null);
  const renderedCandles = useRef<readonly ChartCandle[]>([]);
  const [chartInstance, setChartInstance] = useState<IChartApi | null>(null);
  const [priceInstance, setPriceInstance] = useState<ISeriesApi<"Candlestick"> | null>(null);

  const [palette, setPalette] = useState<ChartPalette>(FALLBACK_PALETTE);
  const [viewportRevision, setViewportRevision] = useState(0);
  const [fillLabels, setFillLabels] = useState<FillLabel[]>([]);
  const [showOscillators, setShowOscillators] = useState(true);
  const [paneLayout, setPaneLayout] = useState<readonly { id: string; top: number }[]>([]);
  const [hover, setHover] = useState<Hover | null>(null);
  const [keyboard, setKeyboard] = useState<Hover | null>(null);
  const [cursor, setCursor] = useState<number | null>(null);
  const hintId = useId();
  const [studioOpen, setStudioOpen] = useState(false);
  const [drawingSessions, setDrawingSessions] = useState<Record<string, DrawingHistory>>({});
  const [drawingTool, setDrawingTool] = useState<{ frame: string; tool: DrawingTool; pending: DrawingPoint | null }>({ frame: frameKey, tool: "inspect", pending: null });
  const [drawingMessage, setDrawingMessage] = useState("");
  const drawingHistory = drawingSessions[frameKey] ?? EMPTY_DRAWINGS;
  const manualToolsVisible = !hideManualTools;
  const tool = manualToolsVisible && studioOpen && drawingTool.frame === frameKey ? drawingTool.tool : "inspect";
  const pendingPoint = drawingTool.frame === frameKey ? drawingTool.pending : null;

  function changeDrawings(drawings: readonly ChartDrawing[]): void {
    setDrawingSessions((sessions) => ({ ...sessions, [frameKey]: commitDrawings(sessions[frameKey] ?? EMPTY_DRAWINGS, drawings) }));
  }

  function chooseDrawingTool(next: DrawingTool): void {
    setDrawingTool({ frame: frameKey, tool: next, pending: null });
    setDrawingMessage("");
  }

  function addDrawingPoint(point: DrawingPoint): void {
    if (tool === "inspect") return;
    if (drawingHistory.present.length >= MAX_DRAWINGS) { setDrawingMessage("Drawing limit reached. Delete a drawing before adding another."); return; }
    if (tool === "trendline" && pendingPoint === null) {
      setDrawingTool({ frame: frameKey, tool, pending: point }); setDrawingMessage(""); return;
    }
    try {
      const drawing = createDrawing(crypto.randomUUID(), tool, pendingPoint === null ? [point] : [pendingPoint, point]);
      changeDrawings([...drawingHistory.present, drawing]);
      chooseDrawingTool("inspect");
      setDrawingMessage(`${drawing.label} added. Edit its price or name below.`);
    } catch { setDrawingMessage("Choose a different candle for the second anchor."); }
  }

  useEffect(() => {
    const element = host.current;
    if (element !== null) setPalette(readPalette(element));
  }, []);

  const dataRef = useRef({ candles, bucketSeconds, initialBars, hasMore, loadingOlder, olderError, onLoadOlder });

  useEffect(() => {
    dataRef.current = { candles, bucketSeconds, initialBars, hasMore, loadingOlder, olderError, onLoadOlder };
  }, [candles, bucketSeconds, initialBars, hasMore, loadingOlder, olderError, onLoadOlder]);

  const ohlc = useMemo<CandlestickData<Time>[]>(
    () =>
      candles.map((candle) => ({
        time: candle.ts as UTCTimestamp,
        open: candle.o,
        high: candle.h,
        low: candle.l,
        close: candle.c,
      })),
    [candles],
  );

  const volume = useMemo<HistogramData<Time>[]>(
    () =>
      candles.filter((candle) => candle.v !== null).map((candle) => ({
        time: candle.ts as UTCTimestamp,
        value: candle.v as number,
        color: withAlpha(candle.c >= candle.o ? palette.pos : palette.neg, 0.28),
      })),
    [candles, palette],
  );

  const markers = useMemo(() => {
    if (!showEvents) return [];
    const events = buildMarkers(candles, bucketSeconds, trades, liquidations, palette);
    return markerShapesOnly ? events.map((marker) => ({ ...marker, text: "" })) : events;
  }, [candles, bucketSeconds, trades, liquidations, showEvents, markerShapesOnly, palette]);

  useEffect(() => {
    const chart = chartRef.current;
    const price = priceRef.current;
    const element = host.current;
    const range = chart?.timeScale().getVisibleLogicalRange() ?? null;
    if (!showEvents || markerShapesOnly || candles.length === 0 || chart === null || price === null || element === null || range === null) {
      setFillLabels([]);
      return;
    }

    const byTime = new Map(candles.map((candle, index) => [candle.ts, index]));
    const candidates: Array<{
      id: string;
      kind: FillLabel["kind"];
      text: string;
      x: number;
      y: number;
      ts: number;
    }> = [];

    for (const trade of trades) {
      const events = [
        {
          id: `${trade.entry_ts}:entry`,
          ts: trade.entry_ts,
          price: trade.entry_price,
          kind: "entry" as const,
          text: `${trade.side === "long" ? "Long" : "Short"} @${formatPrice(trade.entry_price)}`,
        },
        {
          id: `${trade.exit_ts}:exit`,
          ts: trade.exit_ts,
          price: trade.exit_price,
          kind: (trade.exit_reason === "liquidation"
            ? "liquidation"
            : trade.pnl_usd >= 0
              ? "positive-exit"
              : "negative-exit") as FillLabel["kind"],
          text: `${EXIT_LABEL[trade.exit_reason] ?? trade.exit_reason} @${formatPrice(trade.exit_price)}`,
        },
      ];

      for (const event of events) {
        const barTime = snapToBucket(event.ts, bucketSeconds);
        const index = byTime.get(barTime);
        if (index === undefined || index < range.from || index > range.to) continue;
        const x = chart.timeScale().timeToCoordinate(barTime as UTCTimestamp);
        const y = price.priceToCoordinate(event.price);
        if (x === null || y === null || x < 0 || x > element.clientWidth || y < 0 || y > element.clientHeight) {
          continue;
        }
        candidates.push({ id: event.id, kind: event.kind, text: event.text, x, y, ts: event.ts });
      }
    }

    candidates.sort((a, b) => a.ts - b.ts || a.id.localeCompare(b.id));
    const positions = layoutCallouts(candidates, {
      width: chart.paneSize(0).width,
      height: chart.panes()[0]?.getHeight() ?? element.clientHeight,
    });
    const byId = new Map(candidates.map((candidate) => [candidate.id, candidate]));
    setFillLabels(
      positions.flatMap((position) => {
        const candidate = byId.get(position.id);
        return candidate === undefined
          ? []
          : [{
              id: candidate.id,
              kind: candidate.kind,
              text: candidate.text,
              ts: candidate.ts,
              left: position.left,
              top: position.top,
            }];
      }),
    );
  }, [candles, trades, showEvents, markerShapesOnly, bucketSeconds, viewportRevision]);

  const oscillatorCount = groups.filter((group) => group.pane === "oscillator" && group.lines.length > 0).length;
  const drawableGroups = useMemo(
    () => (showOscillators ? groups : groups.filter((group) => group.pane !== "oscillator")),
    [groups, showOscillators],
  );
  const overlayGroups = groups.filter((group) => group.pane !== "oscillator" || !showOscillators || group.lines.length === 0);
  const oscillatorGroups = drawableGroups.filter((group) => group.pane === "oscillator" && group.lines.length > 0);

  // Create the chart once. Everything after this updates data and options on the
  // same instance, so a re-render, a marker toggle or an older page never resets
  // the reader's zoom, pan or hover.
  useEffect(() => {
    const element = host.current;
    if (element === null) return;

    const chart = createChart(element, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: readPalette(element).muted,
        fontSize: 11,
        attributionLogo: true,
        panes: {
          separatorColor: getComputedStyle(element).getPropertyValue("--border").trim(),
          separatorHoverColor: getComputedStyle(element).getPropertyValue("--accent-line").trim(),
        },
      },
      grid: {
        vertLines: { color: GRID, style: LineStyle.Solid },
        horzLines: { color: GRID, style: LineStyle.Solid },
      },
      rightPriceScale: {
        borderVisible: false,
        scaleMargins: { top: 0.12, bottom: 0.24 },
      },
      timeScale: {
        borderVisible: false,
        timeVisible: true,
        secondsVisible: false,
        rightOffset: RIGHT_OFFSET,
      },
      handleScroll: {
        mouseWheel: true,
        pressedMouseMove: true,
        horzTouchDrag: true,
        vertTouchDrag: false,
      },
      handleScale: {
        axisPressedMouseMove: { time: true, price: true },
        mouseWheel: true,
        pinch: true,
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "rgba(241,245,242,0.3)", width: 1, labelBackgroundColor: "#13271d" },
        horzLine: { color: "rgba(241,245,242,0.18)", width: 1, labelBackgroundColor: "#13271d" },
      },
      localization: {
        timeFormatter: (time: Time) => formatShortTimestamp(Number(time)),
      },
    });

    const releaseTypography = bindChartTypography(chart, element);
    const priceSeries = chart.addSeries(CandlestickSeries, {
      upColor: readPalette(element).pos,
      downColor: readPalette(element).neg,
      borderUpColor: readPalette(element).pos,
      borderDownColor: readPalette(element).neg,
      wickUpColor: readPalette(element).pos,
      wickDownColor: readPalette(element).neg,
      priceFormat: { type: "price", precision: 4, minMove: 0.0001 },
      priceLineStyle: LineStyle.Dotted,
      priceLineColor: "rgba(241,245,242,0.35)",
      lastValueVisible: true,
    });

    const volumeSeries = chart.addSeries(
      HistogramSeries,
      {
        priceFormat: { type: "volume" },
        priceScaleId: "volume",
        lastValueVisible: false,
        priceLineVisible: false,
      },
      0,
    );
    chart.priceScale("volume").applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });

    const markersPlugin = createSeriesMarkers(priceSeries, []);

    chartRef.current = chart;
    priceRef.current = priceSeries;
    volumeRef.current = volumeSeries;
    markersRef.current = markersPlugin;
    setChartInstance(chart);
    setPriceInstance(priceSeries);

    chart.subscribeCrosshairMove((param) => {
      if (param.time === undefined || param.point === undefined) {
        setHover(null);
        return;
      }
      setHover({
        ts: Number(param.time),
        ...tooltipPosition(param.point, { width: element.clientWidth, height: element.clientHeight }, 320),
      });
      // The pointer takes over from the keyboard cursor, so the two cannot
      // disagree about which candle is being read.
      setKeyboard(null);
      setCursor(null);
    });

    chart.timeScale().subscribeVisibleLogicalRangeChange(() => {
      setViewportRevision((revision) => revision + 1);
    });

    let pageTimer: ReturnType<typeof setTimeout> | undefined;
    chart.timeScale().subscribeVisibleLogicalRangeChange((range) => {
      clearTimeout(pageTimer);
      if (range === null) return;
      const current = dataRef.current;
      if (!current.hasMore || current.loadingOlder || current.olderError !== null) return;
      if (range.from > PAGE_TRIGGER_BARS) return;
      pageTimer = setTimeout(() => {
        const latest = dataRef.current;
        const visible = chart.timeScale().getVisibleLogicalRange();
        if (visible !== null && visible.from <= PAGE_TRIGGER_BARS && latest.hasMore && !latest.loadingOlder && latest.olderError === null) {
          latest.onLoadOlder();
        }
      }, 180);
    });

    const onDoubleClick = () => {
      const current = dataRef.current;
      if (current.candles.length === 0) return;
      const last = current.candles.length - 1;
      const visibleBars = Math.max(current.initialBars, 90);
      chart.timeScale().setVisibleLogicalRange({
        from: last - visibleBars + 1,
        to: last + RIGHT_OFFSET,
      });
    };
    element.addEventListener("dblclick", onDoubleClick);

    const resize = new ResizeObserver(() => {
      setViewportRevision((revision) => revision + 1);
      const height = element.clientHeight;
      const panes = chart.panes();
      if (panes.length > 1) {
        panes[0]?.setStretchFactor(Math.max(240, height - (panes.length - 1) * 100));
        for (let index = 1; index < panes.length; index += 1) panes[index]?.setStretchFactor(100);
      }
    });
    resize.observe(element);

    return () => {
      releaseTypography();
      clearTimeout(pageTimer);
      element.removeEventListener("dblclick", onDoubleClick);
      resize.disconnect();
      markersRef.current = null;
      indicatorRef.current = [];
      setChartInstance(null);
      setPriceInstance(null);
      chartRef.current = null;
      priceRef.current = null;
      volumeRef.current = null;
      initialised.current = false;
      frameRef.current = null;
      chart.remove();
    };
  }, []);

  useEffect(() => {
    const element = host.current;
    if (element !== null) chartRef.current?.applyOptions({ layout: { textColor: readPalette(element).muted } });
  }, [seriesTheme]);

  // Data and viewport. On a new pool or timeframe the chart frames the newest
  // window; on a merge it restores the exact time range the reader was seeing.
  useEffect(() => {
    const chart = chartRef.current;
    const price = priceRef.current;
    const volumeSeries = volumeRef.current;
    if (chart === null || price === null || volumeSeries === null) return;
    if (candles.length === 0) return;

    const previous = chart.timeScale().getVisibleLogicalRange();
    const previousCandles = renderedCandles.current;
    const frameChanged = frameRef.current !== frameKey;
    const first = !initialised.current;
    renderedCandles.current = candles;

    price.setData(ohlc);
    volumeSeries.setData(volume);
    markersRef.current?.setMarkers(markers);

    const lastIndex = candles.length - 1;

    if (first || frameChanged) {
      const visibleBars = Math.max(initialBars, 90);
      chart.timeScale().setVisibleLogicalRange({
        from: lastIndex - visibleBars + 1,
        to: lastIndex + RIGHT_OFFSET,
      });
      initialised.current = true;
      frameRef.current = frameKey;
      return;
    }

    if (previous === null) return;
    if (followReachedTail && (previous.to >= previousCandles.length - 1 || previous.from > lastIndex)) {
      const width = previous.to - previous.from;
      chart.timeScale().setVisibleLogicalRange({ from: lastIndex + RIGHT_OFFSET - width, to: lastIndex + RIGHT_OFFSET });
      return;
    }
    const restored = historyLogicalRange(previousCandles, candles, previous);
    try {
      if (restored !== null) chart.timeScale().setVisibleLogicalRange(restored);
    } catch {
      // The saved range no longer intersects the series (a replaced window).
      chart.timeScale().setVisibleLogicalRange({
        from: lastIndex - Math.max(initialBars, 90) + 1,
        to: lastIndex + RIGHT_OFFSET,
      });
    }
  }, [ohlc, volume, markers, candles, frameKey, initialBars, followReachedTail]);

  // Price format follows the instrument's precision without rebuilding the chart.
  useEffect(() => {
    priceRef.current?.applyOptions({
      priceFormat: { type: "price", precision, minMove: 10 ** -precision },
    });
  }, [precision]);

  // Entry, stop, target and liquidation lines for the selected trade. They are
  // rebuilt rather than mutated so a hidden level cannot leave a stale line.
  useEffect(() => {
    const price = priceRef.current;
    if (price === null) return;
    for (const line of levelRef.current) price.removePriceLine(line);
    levelRef.current = levels.map((level) =>
      price.createPriceLine({
        price: level.price,
        color: levelColour(level.key, palette),
        lineWidth: 1,
        lineStyle:
          level.key === "entry"
            ? LineStyle.Solid
            : level.key === "liquidation"
              ? LineStyle.Dotted
              : LineStyle.Dashed,
        axisLabelVisible: true,
        title: level.label,
      }),
    );
  }, [levels, palette]);

  // Indicator series. Price and volume panes keep their own series; oscillator
  // panes are rebuilt as a set when the selection changes, and the time scale is
  // never touched, so the viewport survives.
  useEffect(() => {
    const chart = chartRef.current;
    if (chart === null) return;

    for (const series of indicatorRef.current) chart.removeSeries(series);
    indicatorRef.current = [];
    while (chart.panes().length > 1) chart.removePane(chart.panes().length - 1);

    let oscillatorIndex = 1;
    const paneGroups: Array<{ id: string; pane: number }> = [];

    for (const group of drawableGroups) {
      if (group.lines.length === 0) continue;
      if (group.pane === "legend") continue;
      const paneIndex = group.pane === "price" || group.pane === "volume" ? 0 : oscillatorIndex;
      if (group.pane === "oscillator") {
        chart.addPane();
        paneGroups.push({ id: group.id, pane: paneIndex });
        oscillatorIndex += 1;
      }

      for (const [lineIndex, line] of group.lines.entries()) {
        const scale = group.scale;
        const autoscale =
          scale === undefined
            ? {}
            : {
                autoscaleInfoProvider: () => ({
                  priceRange: { minValue: scale.minimum, maxValue: scale.maximum },
                }),
              };
        const base = {
          priceLineVisible: false,
          lastValueVisible: group.pane === "oscillator",
          priceScaleId: group.pane === "volume" ? "volume" : undefined,
          priceFormat: priceFormatFor(group.format, precision),
          ...autoscale,
        };

        if (line.style === "histogram") {
          const series = chart.addSeries(
            HistogramSeries,
            {
              ...base,
              color: line.color,
              base: 0,
            },
            paneIndex,
          ) as AnySeries;
          series.setData(
            line.points.map((point) => ({
              time: point.time as UTCTimestamp,
              value: point.value,
            })),
          );
          indicatorRef.current.push(series);
        } else {
          const series = chart.addSeries(
            LineSeries,
            {
              ...base,
              color: line.color,
              lineWidth: line.width,
              lineStyle: line.dashed ? LineStyle.Dashed : LineStyle.Solid,
              crosshairMarkerVisible: false,
            },
            paneIndex,
          ) as AnySeries;
          series.setData(
            line.points.map<LineData<Time>>((point) => ({
              time: point.time as UTCTimestamp,
              value: point.value,
            })),
          );
          indicatorRef.current.push(series);
          if (group.pane === "oscillator") series.priceScale().applyOptions({ scaleMargins: { top: 0.28, bottom: 0.12 } });
          if (lineIndex === 0) {
            for (const value of oscillatorGuides(group.meta.name)) series.createPriceLine({
              price: value, color: palette.muted, lineWidth: 1, lineStyle: LineStyle.Dashed,
              axisLabelVisible: false, title: "",
            });
          }
        }
      }
    }

    const height = host.current?.clientHeight ?? 0;
    if (height > 0) {
      const panes = chart.panes();
      panes[0]?.setStretchFactor(Math.max(240, height - (panes.length - 1) * 100));
      for (let index = 1; index < panes.length; index += 1) panes[index]?.setStretchFactor(100);
    }
    const layoutFrame = requestAnimationFrame(() => {
      const panes = chart.panes();
      setPaneLayout(paneGroups.map(({ id, pane }) => ({ id, top: panes.slice(0, pane).reduce((sum, current) => sum + current.getHeight(), 0) })));
    });
    return () => cancelAnimationFrame(layoutFrame);
  }, [drawableGroups, precision, palette]);

  useEffect(() => {
    const chart = chartRef.current;
    const price = priceRef.current;
    if (!bandFill || chart === null || price === null) return;
    const fills = drawableGroups.filter((group) => group.meta.name === "bbands").flatMap((group) => {
      const upper = group.lines.find((line) => line.identity?.component === "upper");
      const lower = group.lines.find((line) => line.identity?.component === "lower");
      return upper === undefined || lower === undefined ? [] : [bandFillPrimitive(chart, price,
        bandSegments(upper.points, lower.points, upper.history.length > 1
          ? (upper.history[0]?.endTs ?? bucketSeconds) - (upper.history[0]?.ts ?? 0) : bucketSeconds), upper.color)];
    });
    for (const fill of fills) price.attachPrimitive(fill);
    return () => { if (chartRef.current === chart) for (const fill of fills) price.detachPrimitive(fill); };
  }, [bandFill, drawableGroups, bucketSeconds]);

  useEffect(() => {
    const chart = chartRef.current;
    if (chart === null) return;
    const layoutFrame = requestAnimationFrame(() => {
      const panes = chart.panes();
      setPaneLayout((previous) => previous.map((pane, index) => ({ ...pane, top: panes.slice(0, index + 1).reduce((sum, current) => sum + current.getHeight(), 0) })));
    });
    return () => cancelAnimationFrame(layoutFrame);
  }, [viewportRevision]);

  useEffect(() => {
    const chart = chartRef.current;
    const price = priceRef.current;
    if (chart === null || price === null) return;
    const lines: IPriceLine[] = [];
    const series: ISeriesApi<"Line">[] = [];
    for (const drawing of drawingHistory.present) {
      if (!drawing.visible) continue;
      const first = drawing.points[0];
      if (first === undefined) continue;
      if (drawing.kind === "horizontal") {
        lines.push(price.createPriceLine({ price: first.price, color: palette.accent, lineWidth: 1,
          lineStyle: LineStyle.Dashed, axisLabelVisible: true, title: drawing.label }));
      } else {
        const line = chart.addSeries(LineSeries, { color: palette.accent, lineWidth: 2,
          priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false,
          autoscaleInfoProvider: () => null });
        const known = new Set(candles.map((candle) => candle.ts));
        line.setData(drawing.points.filter((point) => known.has(point.time)).map((point) => ({ time: point.time as UTCTimestamp, value: point.price })));
        series.push(line);
      }
    }
    return () => { if (chartRef.current !== chart) return; for (const line of lines) price.removePriceLine(line); for (const line of series) chart.removeSeries(line); };
  }, [drawingHistory.present, palette, candles]);

  useEffect(() => {
    const chart = chartRef.current;
    const price = priceRef.current;
    if (chart === null || price === null || tool === "inspect") return;
    const click = (event: { time?: Time; point?: { x: number; y: number } }) => {
      if (event.time === undefined || event.point === undefined || event.point.y >= (chart.panes()[0]?.getHeight() ?? 0)) return;
      const time = Number(event.time);
      const value = price.coordinateToPrice(event.point.y);
      if (value === null || !Number.isFinite(value) || value <= 0 || !candles.some((candle) => candle.ts === time)) return;
      addDrawingPoint({ time, price: value });
    };
    chart.subscribeClick(click);
    chart.applyOptions({ handleScroll: { pressedMouseMove: false, horzTouchDrag: false } });
    return () => {
      if (chartRef.current !== chart) return;
      chart.unsubscribeClick(click);
      chart.applyOptions({ handleScroll: { pressedMouseMove: true, horzTouchDrag: true } });
    };
  });

  const active = hover ?? keyboard;
  const shownIndex =
    active === null ? candles.length - 1 : nearestIndexAtOrBefore(candles, active.ts);
  const shown = candles[shownIndex] ?? null;
  const legendTs = shown?.ts ?? null;
  const readout = readCandle(shown);
  function legendValues(group: IndicatorGroup) {
    return group.lines.map((line) => ({
      id: line.id, label: line.label, colour: line.color,
      dashed: line.dashed, width: line.width,
      value: formatLegendValue(group.format, legendTs === null ? line.last : valueAt(line, legendTs, bucketSeconds), precision),
    }));
  }

  function positionFor(index: number): Hover | null {
    const chart = chartRef.current;
    const price = priceRef.current;
    const element = host.current;
    const candle = candles[index];
    if (chart === null || price === null || element === null || candle === undefined) return null;

    const x = chart.timeScale().timeToCoordinate(candle.ts as UTCTimestamp);
    const y = price.priceToCoordinate(candle.c);
    if (x === null || y === null) return null;

    return {
      ts: candle.ts,
      ...tooltipPosition({ x, y }, { width: element.clientWidth, height: element.clientHeight }, 320),
    };
  }

  function onKeyDown(event: React.KeyboardEvent<HTMLDivElement>) {
    if (candles.length === 0 || event.metaKey || event.ctrlKey || event.altKey) return;
    const current = cursor ?? candles.length - 1;
    let next: number;
    if (event.key === "ArrowLeft") next = Math.max(0, current - 1);
    else if (event.key === "ArrowRight") next = Math.min(candles.length - 1, current + 1);
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = candles.length - 1;
    else if (event.key === "Escape") {
      chooseDrawingTool("inspect");
      setCursor(null);
      setKeyboard(null);
      setHover(null);
      return;
    } else return;

    event.preventDefault();
    setHover(null);
    setCursor(next);
    setKeyboard(positionFor(next));

    const chart = chartRef.current;
    const range = chart?.timeScale().getVisibleLogicalRange() ?? null;
    if (chart !== null && range !== null && (next < range.from || next > range.to)) {
      chart.timeScale().setVisibleLogicalRange({
        from: Math.max(0, next - 20),
        to: next + 20,
      });
      requestAnimationFrame(() => setKeyboard(positionFor(next)));
    }
  }

  const announcement =
    keyboard === null || readout === null
      ? ""
      : `Candle ${formatShortTimestamp(readout.ts)} UTC. Open ${formatPrice(
          readout.open,
        )}, high ${formatPrice(readout.high)}, low ${formatPrice(readout.low)}, close ${formatPrice(
          readout.close,
          )}, volume ${readout.volume === null ? "unavailable" : formatCompact(readout.volume)}.`;

  return (
    <div className="relative min-w-0 max-w-full">
      <OhlcvLegend
        readout={readout}
        label={label}
        timeframe={timeframeLabel}
        density={density}
        onDensityChange={onDensityChange}
      />

      {groups.length === 0 ? null : (
        <div className="flex flex-wrap items-baseline gap-x-4 gap-y-0.5 px-1 pb-1.5 text-[10px] leading-4">
          {overlayGroups.map((group) => <div key={group.id}>
            <IndicatorLegend label={group.label} values={legendValues(group)} study={group.source === "study"} />
            {group.unavailable === null ? null : <span className="text-faint" title={group.unavailable}>not drawable</span>}
          </div>)}
          {oscillatorCount === 0 ? null : (
            <button
              type="button"
              aria-pressed={showOscillators}
              onClick={() => setShowOscillators((visible) => !visible)}
              className="min-h-11 rounded-full px-2 text-[11px] text-muted underline decoration-line-strong underline-offset-2 hover:text-ink focus-visible:outline-2 focus-visible:outline-accent"
            >
              {showOscillators ? "Hide oscillators" : `Show oscillators (${oscillatorCount})`}
            </button>
          )}
        </div>
      )}

      {compact || !manualToolsVisible ? null : <div className="flex flex-wrap items-center justify-between gap-2 border-y border-line px-1 py-2">
        <button type="button" aria-expanded={studioOpen} onClick={() => { setStudioOpen((open) => !open); chooseDrawingTool("inspect"); }}
          className="min-h-11 rounded-input border border-line-strong bg-surface-2 px-3 text-xs text-ink focus-visible:outline-2 focus-visible:outline-accent motion-safe:transition-colors motion-safe:duration-100 hover:bg-surface-3">{studioOpen ? "Close drawing tools" : "Price action drawings"}</button>
        <span className="text-xs text-muted">Manual annotations · {drawingHistory.present.length} drawings · session only</span>
      </div>}
      <div className={manualToolsVisible && studioOpen && !compact ? "grid min-w-0 lg:grid-cols-[minmax(0,1fr)_280px]" : "min-w-0"}>
      <div className="relative min-w-0">
        <div
          ref={host}
          role="group"
          aria-roledescription="Candlestick chart"
          aria-label="Candlestick price chart with volume, indicators and trade markers"
          aria-describedby={hintId}
          tabIndex={0}
          onKeyDown={onKeyDown}
          onBlur={() => {
            setKeyboard(null);
            setCursor(null);
          }}
          className={`tnum ${heightClass} w-full overflow-hidden rounded-[10px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 ${tool === "inspect" ? "" : "cursor-crosshair"}`}
          style={oscillatorGroups.length === 0 ? undefined : { minHeight: 340 + oscillatorGroups.length * 100 }}
        />

        <ResearchOverlayLayer
          chart={chartInstance}
          priceSeries={priceInstance}
          host={host}
          candles={candles}
          overlays={researchOverlays}
          revision={`${viewportRevision}:${oscillatorGroups.length}:${groups.map((group) => group.id).join(",")}`}
        />

        {paneLayout.map((pane) => {
          const group = oscillatorGroups.find((item) => item.id === pane.id);
          return group === undefined ? null : <div key={pane.id} data-testid="indicator-pane-legend"
            className="pointer-events-none absolute left-2 right-16 z-10 bg-surface/95 px-1 py-0.5" style={{ top: pane.top + 4 }}>
            <IndicatorLegend label={group.label} values={legendValues(group)} study={group.source === "study"} />
          </div>;
        })}
        {volumeAvailable ? null : <span className="pointer-events-none absolute bottom-8 left-3 text-[11px] text-muted">Volume unavailable</span>}
        {tool !== "inspect" || active === null || readout === null ? null : <CandleTooltip readout={readout} left={active.left} top={active.top}
          indicators={groups.flatMap(legendValues)} />}

        {fillLabels.map((callout) => {
          const colour =
            callout.kind === "entry"
              ? palette.accent
              : callout.kind === "liquidation"
                ? palette.warn
                : callout.kind === "positive-exit"
                  ? palette.pos
                  : palette.neg;
          return (
            <span
              key={callout.id}
              data-testid="fill-callout"
              className="tnum pointer-events-none absolute z-[5] max-w-[132px] truncate rounded-full border px-2 py-1 text-[10px] font-medium leading-3 shadow-sm"
              style={{
                left: callout.left,
                top: callout.top,
                color: colour,
                borderColor: colour,
                backgroundColor: "var(--surface-2)",
              }}
              title={`${callout.text} · ${formatShortTimestamp(callout.ts)} UTC`}
            >
              {callout.text}
            </span>
          );
        })}
      </div>
      {manualToolsVisible && studioOpen && !compact ? <DrawingStudio history={drawingHistory} tool={tool} pending={pendingPoint} message={drawingMessage}
        disabled={candles.length === 0 || drawingHistory.present.length >= MAX_DRAWINGS}
        onTool={chooseDrawingTool} onChange={changeDrawings}
        onUndo={() => { setDrawingSessions((sessions) => ({ ...sessions, [frameKey]: undoDrawing(sessions[frameKey] ?? EMPTY_DRAWINGS) })); chooseDrawingTool("inspect"); }}
        onRedo={() => { setDrawingSessions((sessions) => ({ ...sessions, [frameKey]: redoDrawing(sessions[frameKey] ?? EMPTY_DRAWINGS) })); chooseDrawingTool("inspect"); }}
        onUseCandle={() => { if (shown) addDrawingPoint({ time: shown.ts, price: shown.c }); }} /> : null}
      </div>
      <p id={hintId} className="sr-only">
        Use the left and right arrow keys to inspect candles. Home and End move to the first and
        last bar. Escape clears the selection.
      </p>
      <p className="sr-only" aria-live="polite">
        {announcement}
      </p>

      {loadingOlder ? (
        <div role="status" className="pointer-events-none absolute left-3 top-16 z-10 rounded-full border border-line bg-surface-2/95 px-2.5 py-1 text-[10px] text-muted">
          Loading older bars…
        </div>
      ) : null}

      {olderError === null ? null : (
        <div role="alert" className="absolute left-3 top-16 z-10 max-w-[240px] rounded-panel border border-warn/30 bg-surface-2/95 px-2.5 py-1.5 text-[11px] leading-4 text-warn">
          <p>{olderError}</p>
          <button type="button" onClick={onLoadOlder} className="min-h-11 px-2 underline underline-offset-2 focus-visible:outline-2 focus-visible:outline-accent">Retry older bars</button>
        </div>
      )}

      {compact ? null : (
        <p className="px-1 pt-1 text-[10px] leading-4 text-muted">
          {hasMore ? "Scroll back for older bars" : "Oldest stored bar is on the left"} · wheel to zoom, drag to pan,
          double click to reset. Arrow keys inspect candles.
        </p>
      )}

    </div>
  );
}
