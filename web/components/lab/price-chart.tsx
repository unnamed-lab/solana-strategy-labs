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
import type { ChartCandle } from "@/lib/lab/candles";
import { snapToBucket } from "@/lib/lab/candles";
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

import { OhlcvLegend } from "./ohlcv-legend";

const UP = "#45e08c";
const DOWN = "#ff6172";
const LIQ = "#f6c453";
const ENTRY = "#b8f34b";
const LEVEL_COLOUR: Record<TradeLevel["key"], string> = {
  entry: ENTRY,
  stop: DOWN,
  target: UP,
  liquidation: LIQ,
};
const AXIS_TEXT = "#93a89b";
const GRID = "rgba(255,255,255,0.03)";
const RIGHT_OFFSET = 3;
const PAGE_TRIGGER_BARS = 24;

const DEFAULT_HEIGHT = "h-[320px] sm:h-[400px] 2xl:h-[436px]";

interface PriceChartProps {
  candles: readonly ChartCandle[];
  bucketSeconds: number;
  /** Pool and timeframe identity. A change re-frames the viewport. */
  frameKey: string;
  trades: readonly Trade[];
  liquidations: readonly LiquidationEvent[];
  /** Entry, stop, target and liquidation lines for one executed trade. */
  levels?: readonly TradeLevel[];
  showEvents: boolean;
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
}

interface Hover {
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
        color: long ? UP : DOWN,
        text: `${long ? "Long" : "Short"} ${formatPrice(trade.entry_price)}`,
        size: 1,
      });
    }

    const exit = snapBack(trade.exit_ts);
    if (exit !== null) {
      const long = trade.side === "long";
      const liquidated = trade.exit_reason === "liquidation";
      const colour = liquidated ? LIQ : trade.pnl_usd >= 0 ? UP : DOWN;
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
      color: LIQ,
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

function histogramColour(value: number): string {
  return value >= 0 ? "rgba(69, 224, 140, 0.55)" : "rgba(255, 97, 114, 0.55)";
}

function TooltipRow({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone?: "pos" | "neg";
}) {
  const colour = tone === "pos" ? "text-pos" : tone === "neg" ? "text-neg" : "text-ink";
  return (
    <p className="tnum flex justify-between gap-3 text-muted">
      <span>{label}</span>
      <span className={colour}>{value}</span>
    </p>
  );
}

export function PriceChart({
  candles,
  bucketSeconds,
  frameKey,
  trades,
  liquidations,
  levels = [],
  showEvents,
  precision,
  label,
  timeframeLabel,
  density = "compact",
  onDensityChange,
  groups,
  loadingOlder,
  hasMore,
  olderError,
  onLoadOlder,
  initialBars,
  compact = false,
  heightClass = DEFAULT_HEIGHT,
}: PriceChartProps) {
  const host = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const priceRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volumeRef = useRef<ISeriesApi<"Histogram"> | null>(null);
  const markersRef = useRef<ISeriesMarkersPluginApi<Time> | null>(null);
  const levelRef = useRef<IPriceLine[]>([]);
  const indicatorRef = useRef<AnySeries[]>([]);
  const initialised = useRef(false);
  const frameRef = useRef<string | null>(null);
  const lastPageAt = useRef(0);

  const [hover, setHover] = useState<Hover | null>(null);
  const [keyboard, setKeyboard] = useState<Hover | null>(null);
  const [cursor, setCursor] = useState<number | null>(null);
  const hintId = useId();

  const dataRef = useRef({ candles, bucketSeconds, initialBars, hasMore, loadingOlder, onLoadOlder });

  useEffect(() => {
    dataRef.current = { candles, bucketSeconds, initialBars, hasMore, loadingOlder, onLoadOlder };
  }, [candles, bucketSeconds, initialBars, hasMore, loadingOlder, onLoadOlder]);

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
      candles.map((candle) => ({
        time: candle.ts as UTCTimestamp,
        value: candle.v,
        color: candle.c >= candle.o ? "rgba(69, 224, 140, 0.28)" : "rgba(255, 97, 114, 0.28)",
      })),
    [candles],
  );

  const markers = useMemo(
    () => (showEvents ? buildMarkers(candles, bucketSeconds, trades, liquidations) : []),
    [candles, bucketSeconds, trades, liquidations, showEvents],
  );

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
        textColor: AXIS_TEXT,
        fontFamily: getComputedStyle(element).fontFamily || "sans-serif",
        fontSize: 11,
        attributionLogo: true,
        panes: { separatorColor: "rgba(255,255,255,0.06)", separatorHoverColor: "rgba(169,239,74,0.25)" },
      },
      grid: {
        vertLines: { color: GRID, style: LineStyle.Solid },
        horzLines: { color: GRID, style: LineStyle.Solid },
      },
      rightPriceScale: {
        borderVisible: false,
        scaleMargins: { top: 0.08, bottom: 0.08 },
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

    const priceSeries = chart.addSeries(CandlestickSeries, {
      upColor: UP,
      downColor: DOWN,
      borderUpColor: UP,
      borderDownColor: DOWN,
      wickUpColor: UP,
      wickDownColor: DOWN,
      priceFormat: { type: "price", precision: 4, minMove: 0.0001 },
      priceLineStyle: LineStyle.Dotted,
      priceLineColor: "rgba(241,245,242,0.35)",
      lastValueVisible: true,
    });

    const volumeSeries = chart.addSeries(
      HistogramSeries,
      {
        priceFormat: { type: "volume" },
        lastValueVisible: false,
        priceLineVisible: false,
      },
      1,
    );

    const markersPlugin = createSeriesMarkers(priceSeries, []);

    chartRef.current = chart;
    priceRef.current = priceSeries;
    volumeRef.current = volumeSeries;
    markersRef.current = markersPlugin;

    chart.subscribeCrosshairMove((param) => {
      if (param.time === undefined || param.point === undefined) {
        setHover(null);
        return;
      }
      const width = element.clientWidth;
      const height = element.clientHeight;
      const offsetX = element.offsetLeft;
      const offsetY = element.offsetTop;
      setHover({
        ts: Number(param.time),
        left: Math.max(
          offsetX + 8,
          Math.min(offsetX + param.point.x + 14, offsetX + width - 208),
        ),
        top: Math.max(
          offsetY + 8,
          Math.min(offsetY + param.point.y + 14, offsetY + height - 172),
        ),
      });
      // The pointer takes over from the keyboard cursor, so the two cannot
      // disagree about which candle is being read.
      setKeyboard(null);
      setCursor(null);
    });

    chart.timeScale().subscribeVisibleLogicalRangeChange((range) => {
      if (range === null) return;
      const current = dataRef.current;
      if (!current.hasMore || current.loadingOlder) return;
      if (range.from > PAGE_TRIGGER_BARS) return;
      const now = Date.now();
      if (now - lastPageAt.current < 900) return;
      lastPageAt.current = now;
      current.onLoadOlder();
    });

    const onDoubleClick = () => {
      const current = dataRef.current;
      if (current.candles.length === 0) return;
      const last = current.candles.length - 1;
      chart.timeScale().setVisibleLogicalRange({
        from: Math.max(0, last - current.initialBars + 1),
        to: last + RIGHT_OFFSET,
      });
    };
    element.addEventListener("dblclick", onDoubleClick);

    const resize = new ResizeObserver(() => {
      const height = element.clientHeight;
      const volumePane = chart.panes()[1];
      volumePane?.setHeight(Math.max(40, Math.min(96, Math.round(height * 0.18))));
      const panes = chart.panes();
      if (panes.length > 2) {
        const each = Math.max(58, Math.min(96, Math.round(height * 0.16)));
        for (let index = 2; index < panes.length; index += 1) panes[index]?.setHeight(each);
      }
    });
    resize.observe(element);

    return () => {
      element.removeEventListener("dblclick", onDoubleClick);
      resize.disconnect();
      markersRef.current = null;
      indicatorRef.current = [];
      chartRef.current = null;
      priceRef.current = null;
      volumeRef.current = null;
      initialised.current = false;
      frameRef.current = null;
      chart.remove();
    };
  }, []);

  // Data and viewport. On a new pool or timeframe the chart frames the newest
  // window; on a merge it restores the exact time range the reader was seeing.
  useEffect(() => {
    const chart = chartRef.current;
    const price = priceRef.current;
    const volumeSeries = volumeRef.current;
    if (chart === null || price === null || volumeSeries === null) return;
    if (candles.length === 0) return;

    const previous = chart.timeScale().getVisibleRange();
    const frameChanged = frameRef.current !== frameKey;
    const first = !initialised.current;

    price.setData(ohlc);
    volumeSeries.setData(volume);
    markersRef.current?.setMarkers(markers);

    const lastIndex = candles.length - 1;

    if (first || frameChanged) {
      const lastTs = (candles[lastIndex] as ChartCandle).ts;
      const anchorTs =
        previous !== null && Number(previous.to) <= lastTs ? Number(previous.to) : lastTs;
      const index = nearestIndexAtOrBefore(candles, anchorTs);
      chart.timeScale().setVisibleLogicalRange({
        from: Math.max(0, index - initialBars + 1),
        to: index + RIGHT_OFFSET,
      });
      initialised.current = true;
      frameRef.current = frameKey;
      return;
    }

    if (previous === null) return;
    try {
      chart.timeScale().setVisibleRange(previous);
    } catch {
      // The saved range no longer intersects the series (a replaced window).
      chart.timeScale().setVisibleLogicalRange({
        from: Math.max(0, lastIndex - initialBars + 1),
        to: lastIndex + RIGHT_OFFSET,
      });
    }
  }, [ohlc, volume, markers, candles, frameKey, initialBars]);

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
        color: LEVEL_COLOUR[level.key],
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
  }, [levels]);

  // Indicator series. Price and volume panes keep their own series; oscillator
  // panes are rebuilt as a set when the selection changes, and the time scale is
  // never touched, so the viewport survives.
  useEffect(() => {
    const chart = chartRef.current;
    if (chart === null) return;

    for (const series of indicatorRef.current) chart.removeSeries(series);
    indicatorRef.current = [];
    while (chart.panes().length > 2) chart.removePane(chart.panes().length - 1);

    let oscillatorIndex = 2;

    for (const group of groups) {
      if (group.lines.length === 0) continue;
      if (group.pane === "legend") continue;
      const paneIndex = group.pane === "price" ? 0 : group.pane === "volume" ? 1 : oscillatorIndex;
      if (group.pane === "oscillator") {
        chart.addPane();
        oscillatorIndex += 1;
      }

      for (const line of group.lines) {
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
          lastValueVisible: false,
          priceFormat: priceFormatFor(group.format, precision),
          ...autoscale,
        };

        if (line.style === "histogram") {
          const series = chart.addSeries(
            HistogramSeries,
            {
              ...base,
              color: histogramColour(1),
              base: 0,
            },
            paneIndex,
          ) as AnySeries;
          series.setData(
            line.points.map((point) => ({
              time: point.time as UTCTimestamp,
              value: point.value,
              color: histogramColour(point.value),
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
        }
      }
    }

    const height = host.current?.clientHeight ?? 0;
    if (height > 0) {
      const panes = chart.panes();
      const each = Math.max(58, Math.min(96, Math.round(height * 0.16)));
      for (let index = 2; index < panes.length; index += 1) panes[index]?.setHeight(each);
    }
  }, [groups, precision]);

  const active = hover ?? keyboard;
  const shownIndex =
    active === null ? candles.length - 1 : nearestIndexAtOrBefore(candles, active.ts);
  const shown = candles[shownIndex] ?? null;
  const legendTs = shown?.ts ?? null;
  const readout = readCandle(shown);

  function positionFor(index: number): Hover | null {
    const chart = chartRef.current;
    const price = priceRef.current;
    const element = host.current;
    const candle = candles[index];
    if (chart === null || price === null || element === null || candle === undefined) return null;

    const x = chart.timeScale().timeToCoordinate(candle.ts as UTCTimestamp);
    const y = price.priceToCoordinate(candle.c);
    if (x === null || y === null) return null;

    const width = element.clientWidth;
    const height = element.clientHeight;
    const offsetX = element.offsetLeft;
    const offsetY = element.offsetTop;
    return {
      ts: candle.ts,
      left: Math.max(offsetX + 8, Math.min(offsetX + x + 14, offsetX + width - 208)),
      top: Math.max(offsetY + 8, Math.min(offsetY + y - 12, offsetY + height - 172)),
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
        )}, volume ${formatCompact(readout.volume)}.`;

  return (
    <div className="relative">
      <OhlcvLegend
        readout={readout}
        label={label}
        timeframe={timeframeLabel}
        density={density}
        onDensityChange={onDensityChange}
      />

      {groups.length === 0 ? null : (
        <div className="flex flex-wrap items-baseline gap-x-4 gap-y-0.5 px-1 pb-1.5 text-[10px] leading-4">
          {groups.map((group) => {
            const values =
              group.lines.length === 0
                ? []
                : group.lines.map((line) => ({
                    id: line.id,
                    text: formatLegendValue(
                      group.format,
                      legendTs === null ? line.last : valueAt(line, legendTs, bucketSeconds),
                      precision,
                    ),
                  }));
            return (
              <span key={group.id} className="inline-flex items-center gap-1.5">
                <span
                  aria-hidden
                  className="size-1.5 rounded-full"
                  style={{ background: group.lines[0]?.color ?? "rgba(255,255,255,0.3)" }}
                />
                <span className="text-faint">{group.label}</span>
                {group.source === "study" ? (
                  <span className="rounded-full border border-line px-1 text-[9px] text-faint">study</span>
                ) : null}
                {group.unavailable === null ? (
                  <span className="tnum text-muted">{values.map((value) => value.text).join(" / ")}</span>
                ) : (
                  <span className="text-faint" title={group.unavailable}>
                    not drawable
                  </span>
                )}
              </span>
            );
          })}
        </div>
      )}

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
        className={`${heightClass} w-full rounded-[10px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60`}
      />
      <p id={hintId} className="sr-only">
        Use the left and right arrow keys to inspect candles. Home and End move to the first and
        last bar. Escape clears the selection.
      </p>
      <p className="sr-only" aria-live="polite">
        {announcement}
      </p>

      {loadingOlder ? (
        <div className="pointer-events-none absolute left-3 top-16 z-10 rounded-full border border-line bg-surface-2/95 px-2.5 py-1 text-[10px] text-muted">
          Loading older bars…
        </div>
      ) : null}

      {olderError === null ? null : (
        <div className="pointer-events-none absolute left-3 top-16 z-10 max-w-[240px] rounded-panel border border-warn/30 bg-surface-2/95 px-2.5 py-1.5 text-[10px] leading-4 text-warn">
          {olderError}
        </div>
      )}

      {compact ? null : (
        <p className="px-1 pt-1 text-[10px] leading-4 text-faint">
          {hasMore ? "Scroll back for older bars" : "Oldest stored bar is on the left"} · wheel to zoom, drag to pan,
          double click to reset. Arrow keys inspect candles.
        </p>
      )}

      {active === null || readout === null ? null : (
        <div
          aria-hidden
          data-testid="candle-tooltip"
          className="pointer-events-none absolute z-10 w-[196px] rounded-input border border-line-strong bg-surface-2/95 px-2.5 py-2 text-[10px] leading-4 shadow-lg"
          style={{ left: active.left, top: active.top }}
        >
          <p className="tnum text-faint">
            {formatShortTimestamp(readout.ts)} UTC · {timeframeLabel}
          </p>
          <div className="mt-1 space-y-0.5">
            <TooltipRow label="Open" value={formatPrice(readout.open)} />
            <TooltipRow label="High" value={formatPrice(readout.high)} />
            <TooltipRow label="Low" value={formatPrice(readout.low)} />
            <TooltipRow
              label="Close"
              value={formatPrice(readout.close)}
              tone={readout.up ? "pos" : "neg"}
            />
            <TooltipRow
              label="Change"
              value={
                readout.changeFraction === null
                  ? formatSignedChange(readout.change, readout.close)
                  : `${formatSignedChange(readout.change, readout.close)} (${formatPercent(readout.changeFraction)})`
              }
              tone={readout.up ? "pos" : "neg"}
            />
            <TooltipRow label="Volume" value={formatCompact(readout.volume)} />
          </div>
        </div>
      )}
    </div>
  );
}
