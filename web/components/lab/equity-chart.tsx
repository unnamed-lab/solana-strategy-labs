"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  AreaSeries,
  ColorType,
  CrosshairMode,
  LineStyle,
  createChart,
  createSeriesMarkers,
  type IChartApi,
  type ISeriesApi,
  type SeriesMarker,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";

import type { EquityPoint, SplitSegment, Trade } from "@/lib/contract";
import { formatPercent, formatTimestamp, formatUsd } from "@/lib/format";

interface EquityChartProps {
  equity: EquityPoint[];
  trades: Trade[];
  initialEquity: number;
  ranges?: Array<{ id: string; label: string; from: number; to: number }>;
  segments?: SplitSegment[];
  compact?: boolean;
}

interface Hover {
  ts: number;
  value: number | null;
}

interface SplitMark {
  x: number;
  label: string;
}

const SPLIT_LABEL: Record<string, string> = {
  validation: "Validation",
  outOfSample: "Out of sample",
};

export function EquityChart({
  equity,
  trades,
  initialEquity,
  ranges,
  segments,
  compact = false,
}: EquityChartProps) {
  const host = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Area"> | null>(null);
  const [hover, setHover] = useState<Hover | null>(null);
  const [range, setRange] = useState("all");
  const [marks, setMarks] = useState<SplitMark[]>([]);
  const [holdoutFrom, setHoldoutFrom] = useState<number | null>(null);

  const points = useMemo(
    () =>
      equity
        .slice()
        .sort((a, b) => a.ts - b.ts)
        .map((point) => ({ time: point.ts as UTCTimestamp, value: point.equity_usd })),
    [equity],
  );

  const boundaries = useMemo(
    () =>
      (segments ?? [])
        .filter((segment) => segment.name === "validation" || segment.name === "outOfSample")
        .map((segment) => ({ ts: segment.start_ts, label: SPLIT_LABEL[segment.name] ?? segment.name })),
    [segments],
  );

  useEffect(() => {
    const element = host.current;
    if (element === null || points.length === 0) return;

    const chart = createChart(element, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: "#9eb1a5",
        fontFamily: getComputedStyle(element).fontFamily || "sans-serif",
        fontSize: 11,
        attributionLogo: true,
      },
      grid: {
        vertLines: { color: "rgba(255,255,255,0.03)", style: LineStyle.Solid },
        horzLines: { color: "rgba(255,255,255,0.03)", style: LineStyle.Solid },
      },
      rightPriceScale: {
        borderVisible: false,
        scaleMargins: { top: 0.14, bottom: 0.08 },
      },
      timeScale: {
        borderVisible: false,
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 2,
      },
      crosshair: {
        mode: CrosshairMode.Magnet,
        vertLine: { color: "rgba(241,245,242,0.28)", width: 1, labelBackgroundColor: "#13271d" },
        horzLine: { color: "rgba(241,245,242,0.18)", width: 1, labelBackgroundColor: "#13271d" },
      },
      localization: {
        priceFormatter: (price: number) => formatUsd(price),
        timeFormatter: (time: Time) => formatTimestamp(Number(time)),
      },
    });

    const series = chart.addSeries(AreaSeries, {
      lineColor: "#b6f34a",
      topColor: "rgba(182, 243, 74, 0.2)",
      bottomColor: "rgba(182, 243, 74, 0.01)",
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerRadius: 4,
      crosshairMarkerBackgroundColor: "#b6f34a",
      crosshairMarkerBorderColor: "#06130f",
    });

    series.setData(points);

    const index = new Set(points.map((point) => point.time));
    const markers: SeriesMarker<Time>[] = trades
      .filter((trade) => index.has(trade.exit_ts as UTCTimestamp))
      .map((trade) => ({
        time: trade.exit_ts as UTCTimestamp,
        position: "inBar" as const,
        color: trade.pnl_usd >= 0 ? "#36e58c" : "#ff626c",
        shape: "circle" as const,
        size: 1,
      }));
    createSeriesMarkers(series, markers);

    chart.subscribeCrosshairMove((param) => {
      if (param.time === undefined || param.point === undefined) {
        setHover(null);
        return;
      }
      const data = param.seriesData.get(series) as { value?: number } | undefined;
      setHover({ ts: Number(param.time), value: data?.value ?? null });
    });

    const recomputeSplits = () => {
      if (boundaries.length === 0) {
        setMarks([]);
        setHoldoutFrom(null);
        return;
      }
      const timeScale = chart.timeScale();
      const next: SplitMark[] = [];
      for (const boundary of boundaries) {
        const x = timeScale.timeToCoordinate(boundary.ts as UTCTimestamp);
        if (x !== null) next.push({ x, label: boundary.label });
      }
      setMarks(next);

      const holdout = boundaries.find((boundary) => boundary.label === "Out of sample");
      const from =
        holdout === undefined ? null : timeScale.timeToCoordinate(holdout.ts as UTCTimestamp);
      setHoldoutFrom(from);
    };

    chart.timeScale().subscribeVisibleTimeRangeChange(recomputeSplits);

    const observer = new ResizeObserver(() => recomputeSplits());
    observer.observe(element);

    chartRef.current = chart;
    seriesRef.current = series;
    chart.timeScale().fitContent();
    recomputeSplits();

    return () => {
      observer.disconnect();
      chartRef.current = null;
      seriesRef.current = null;
      chart.remove();
    };
  }, [points, trades, boundaries]);

  function chooseRange(id: string) {
    setRange(id);
    const target = ranges?.find((candidate) => candidate.id === id);
    const chart = chartRef.current;
    if (chart === null) return;
    if (target === undefined || id === "all") {
      chart.timeScale().fitContent();
      return;
    }
    chart.timeScale().setVisibleRange({
      from: target.from as UTCTimestamp,
      to: target.to as UTCTimestamp,
    });
  }

  const change = hover !== null && hover.value !== null ? hover.value / initialEquity - 1 : null;

  return (
    <div>
      {compact ? null : (
        <div className="flex flex-wrap items-center justify-between gap-2 px-1 pb-2">
          <div className="flex flex-wrap items-center gap-1" role="group" aria-label="Chart range">
            {(ranges ?? []).map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => chooseRange(item.id)}
                aria-pressed={range === item.id}
                className={[
                  "min-h-8 rounded-full px-2.5 text-[11px] font-medium transition-colors",
                  range === item.id
                    ? "bg-surface-3 text-ink"
                    : "text-muted hover:bg-surface-2 hover:text-ink",
                ].join(" ")}
              >
                {item.label}
              </button>
            ))}
          </div>
          <p className="tnum text-[11px] text-muted">
            {hover === null ? (
              "Hover the line for an equity value"
            ) : (
              <>
                {formatTimestamp(hover.ts)}
                {hover.value === null ? null : (
                  <>
                    {" \u00b7 "}
                    <span className="text-ink">{formatUsd(hover.value)}</span>
                    <span className={change !== null && change < 0 ? "text-neg" : "text-pos"}>
                      {" "}
                      {change === null ? "" : formatPercent(change)}
                    </span>
                  </>
                )}
              </>
            )}
          </p>
        </div>
      )}

      <div className="relative">
        <div
          ref={host}
          role="img"
          aria-label="Marked equity curve with trade exits"
          className={
            compact
              ? "h-[190px] w-full"
              : "chart-in h-[280px] w-full sm:h-[320px] 2xl:h-[340px]"
          }
        />
        {holdoutFrom === null ? null : (
          <div
            aria-hidden
            className="pointer-events-none absolute bottom-7 right-0 top-0 border-l border-dashed border-accent/25 bg-accent/[0.035]"
            style={{ left: holdoutFrom }}
          />
        )}
        {marks.map((mark) => (
          <div
            key={mark.label}
            aria-hidden
            className="pointer-events-none absolute bottom-7 top-0 border-l border-dashed border-line-strong"
            style={{ left: mark.x }}
          >
            {compact ? null : (
              <span className="absolute left-1 top-0.5 whitespace-nowrap text-[9px] uppercase tracking-[0.08em] text-faint">
                {mark.label}
              </span>
            )}
          </div>
        ))}
      </div>

      <p className={compact ? "pt-1 text-[10px] leading-4 text-faint" : "px-1 pt-1 text-[10px] leading-4 text-faint"}>
        Charts by{" "}
        <a
          href="https://www.tradingview.com/lightweight-charts/"
          target="_blank"
          rel="noreferrer"
          className="underline decoration-line-strong underline-offset-2 hover:text-muted"
        >
          TradingView Lightweight Charts
        </a>
        . Equity is marked on every bar, not only at trade closes.
      </p>
    </div>
  );
}
