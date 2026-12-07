"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  CandlestickSeries,
  ColorType,
  CrosshairMode,
  HistogramSeries,
  LineStyle,
  createChart,
  createSeriesMarkers,
  type CandlestickData,
  type HistogramData,
  type SeriesMarker,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";

import type { LiquidationEvent, Trade } from "@/lib/contract";
import { formatCompact, formatPrice, formatShortTimestamp } from "@/lib/format";
import { snapToBucket, type ChartCandle } from "@/lib/lab/candles";

const UP = "#45e08c";
const DOWN = "#ff6172";
const LIQ = "#f6c453";
const AXIS_TEXT = "#93a89b";

interface PriceChartProps {
  candles: readonly ChartCandle[];
  bucketSeconds: number;
  trades: readonly Trade[];
  liquidations: readonly LiquidationEvent[];
  showEvents: boolean;
  precision: number;
  /** Pair and timeframe, shown at the start of the legend. Omitted in the rail. */
  label?: string;
  /** Host height. The rail and the lab need different heights. */
  heightClass?: string;
}

const DEFAULT_HEIGHT = "h-[300px] sm:h-[360px] 2xl:h-[392px]";

interface Hover {
  ts: number;
  o: number;
  h: number;
  l: number;
  c: number;
  v: number;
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

function markerTime(ts: number, bucketSeconds: number, known: ReadonlySet<number>): UTCTimestamp | null {
  const snapped = snapToBucket(ts, bucketSeconds);
  return known.has(snapped) ? (snapped as UTCTimestamp) : null;
}

function buildMarkers(
  candles: readonly ChartCandle[],
  bucketSeconds: number,
  trades: readonly Trade[],
  liquidations: readonly LiquidationEvent[],
): SeriesMarker<Time>[] {
  const known = new Set(candles.map((candle) => candle.ts));
  const markers: SeriesMarker<Time>[] = [];

  for (const trade of trades) {
    const entry = markerTime(trade.entry_ts, bucketSeconds, known);
    if (entry !== null) {
      const long = trade.side === "long";
      markers.push({
        time: entry,
        position: long ? "belowBar" : "aboveBar",
        shape: long ? "arrowUp" : "arrowDown",
        color: long ? UP : DOWN,
        text: long ? "Long" : "Short",
        size: 1,
      });
    }

    const exit = markerTime(trade.exit_ts, bucketSeconds, known);
    if (exit !== null) {
      const long = trade.side === "long";
      const liquidated = trade.exit_reason === "liquidation";
      const colour = liquidated ? LIQ : trade.pnl_usd >= 0 ? UP : DOWN;
      markers.push({
        time: exit,
        position: long ? "aboveBar" : "belowBar",
        shape: liquidated ? "square" : "circle",
        color: colour,
        text: EXIT_LABEL[trade.exit_reason] ?? trade.exit_reason,
        size: 1,
      });
    }
  }

  for (const event of liquidations) {
    const time = markerTime(event.ts, bucketSeconds, known);
    if (time === null) continue;
    markers.push({
      time,
      position: "aboveBar",
      shape: "square",
      color: LIQ,
      text: "Liquidation",
      size: 1,
    });
  }

  return markers.sort((a, b) => Number(a.time) - Number(b.time));
}

export function PriceChart({
  candles,
  bucketSeconds,
  trades,
  liquidations,
  showEvents,
  precision,
  label,
  heightClass = DEFAULT_HEIGHT,
}: PriceChartProps) {
  const host = useRef<HTMLDivElement | null>(null);
  const [hover, setHover] = useState<Hover | null>(null);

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
        color: candle.c >= candle.o ? "rgba(69, 224, 140, 0.32)" : "rgba(255, 97, 114, 0.32)",
      })),
    [candles],
  );

  const markers = useMemo(
    () => (showEvents ? buildMarkers(candles, bucketSeconds, trades, liquidations) : []),
    [candles, bucketSeconds, trades, liquidations, showEvents],
  );

  useEffect(() => {
    const element = host.current;
    if (element === null || ohlc.length === 0) return;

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
        vertLines: { color: "rgba(255,255,255,0.03)", style: LineStyle.Solid },
        horzLines: { color: "rgba(255,255,255,0.03)", style: LineStyle.Solid },
      },
      rightPriceScale: {
        borderVisible: false,
        scaleMargins: { top: 0.08, bottom: 0.08 },
      },
      timeScale: {
        borderVisible: false,
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 3,
        barSpacing: 6,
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
      priceFormat: { type: "price", precision, minMove: 10 ** -precision },
      priceLineStyle: LineStyle.Dotted,
      priceLineColor: "rgba(241,245,242,0.35)",
      lastValueVisible: true,
    });
    priceSeries.setData(ohlc);

    const volumeSeries = chart.addSeries(
      HistogramSeries,
      {
        priceFormat: { type: "volume" },
        lastValueVisible: false,
        priceLineVisible: false,
      },
      1,
    );
    volumeSeries.setData(volume);
    chart.panes()[1]?.setHeight(
      Math.max(28, Math.min(84, Math.round(element.clientHeight * 0.2))),
    );

    if (markers.length > 0) {
      createSeriesMarkers(priceSeries, markers);
    }

    const byTime = new Map(candles.map((candle) => [candle.ts, candle]));

    chart.subscribeCrosshairMove((param) => {
      if (param.time === undefined || param.point === undefined) {
        setHover(null);
        return;
      }
      const candle = byTime.get(Number(param.time));
      if (candle === undefined) {
        setHover(null);
        return;
      }
      const width = element.clientWidth;
      const height = element.clientHeight;
      setHover({
        ts: candle.ts,
        o: candle.o,
        h: candle.h,
        l: candle.l,
        c: candle.c,
        v: candle.v,
        left: Math.max(8, Math.min(param.point.x + 14, width - 168)),
        top: Math.max(8, Math.min(param.point.y + 14, height - 128)),
      });
    });

    chart.timeScale().fitContent();

    // fitContent puts the first bar on the left edge, where the time axis
    // clips its label in half. Set the range explicitly with about 30px of
    // empty space at each end; reading the fitted range is unreliable at
    // creation time, because the pane has not finished laying out.
    const bars = Math.max(1, ohlc.length);
    const pad = Math.max(0.5, (30 * bars) / Math.max(1, element.clientWidth));
    chart.timeScale().setVisibleLogicalRange({ from: -pad, to: bars - 1 + pad });

    return () => {
      chart.remove();
    };
  }, [ohlc, volume, markers, candles, precision]);

  const shown = hover ?? lastCandle(candles);
  const shownUp = shown === null ? true : shown.c >= shown.o;
  const shownChange = shown === null ? null : shown.c - shown.o;
  const shownChangePct =
    shown === null || shown.o === 0 ? null : ((shown.c - shown.o) / shown.o) * 100;

  return (
    <div className="relative">
      <div className="flex flex-wrap items-center gap-x-3.5 gap-y-1 px-1 pb-1.5 text-[10px] leading-4 text-faint">
        {label === undefined || label === "" ? null : (
          <span className="mr-1 text-[11.5px] font-medium text-ink">{label}</span>
        )}
        {shown === null ? (
          <span>No bars</span>
        ) : (
          <>
            <span className="tnum">
              O <span className="text-muted">{formatPrice(shown.o)}</span>
            </span>
            <span className="tnum">
              H <span className="text-muted">{formatPrice(shown.h)}</span>
            </span>
            <span className="tnum">
              L <span className="text-muted">{formatPrice(shown.l)}</span>
            </span>
            <span className="tnum">
              C <span className={shownUp ? "text-pos" : "text-neg"}>{formatPrice(shown.c)}</span>
            </span>
            {shownChange === null || shownChangePct === null ? null : (
              <span className={`tnum ${shownUp ? "text-pos" : "text-neg"}`}>
                {shownChange >= 0 ? "+" : ""}
                {formatPrice(shownChange)} ({shownChangePct >= 0 ? "+" : ""}
                {shownChangePct.toFixed(2)}%)
              </span>
            )}
            <span className="tnum">
              V <span className="text-muted">{formatCompact(shown.v)}</span>
            </span>
            <span className="tnum ml-auto text-faint">{formatShortTimestamp(shown.ts)} UTC</span>
          </>
        )}
      </div>

      <div
        ref={host}
        role="img"
        aria-label="Candlestick price chart with volume and trade markers"
        className={`${heightClass} w-full`}
      />

      {hover === null ? null : (
        <div
          aria-hidden
          className="pointer-events-none absolute z-10 w-[160px] rounded-input border border-line-strong bg-surface-2/95 px-2.5 py-2 text-[10px] leading-4 shadow-lg"
          style={{ left: hover.left, top: hover.top }}
        >
          <p className="tnum text-faint">{formatShortTimestamp(hover.ts)} UTC</p>
          <p className="tnum mt-1 flex justify-between text-muted">
            <span>O</span>
            <span className="text-ink">{formatPrice(hover.o)}</span>
          </p>
          <p className="tnum flex justify-between text-muted">
            <span>H</span>
            <span className="text-ink">{formatPrice(hover.h)}</span>
          </p>
          <p className="tnum flex justify-between text-muted">
            <span>L</span>
            <span className="text-ink">{formatPrice(hover.l)}</span>
          </p>
          <p className="tnum flex justify-between text-muted">
            <span>C</span>
            <span className={hover.c >= hover.o ? "text-pos" : "text-neg"}>
              {formatPrice(hover.c)}
            </span>
          </p>
          <p className="tnum flex justify-between text-muted">
            <span>V</span>
            <span className="text-ink">{formatCompact(hover.v)}</span>
          </p>
        </div>
      )}
    </div>
  );
}

function lastCandle(candles: readonly ChartCandle[]): ChartCandle | null {
  return candles.length === 0 ? null : (candles[candles.length - 1] ?? null);
}
