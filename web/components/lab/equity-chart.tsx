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
  type IPriceLine,
  type ISeriesApi,
  type ISeriesMarkersPluginApi,
  type SeriesMarker,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";

import type { EquityPoint, SplitSegment, Trade } from "@/lib/contract";
import { bindChartTypography } from "@/lib/charts/typography";
import { formatPercent, formatTimestamp, formatUsd } from "@/lib/format";

interface EquityChartProps {
  /** Identity of the run drawn. A change re-frames the chart. */
  runId: string;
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

const LINE = "#b6f34a";

export function EquityChart({
  runId,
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
  const markersRef = useRef<ISeriesMarkersPluginApi<Time> | null>(null);
  const baselineRef = useRef<IPriceLine | null>(null);
  const frameRef = useRef<string | null>(null);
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

  const boundariesRef = useRef(boundaries);

  useEffect(() => {
    boundariesRef.current = boundaries;
  }, [boundaries]);

  const finalEquity = points.length === 0 ? initialEquity : (points[points.length - 1]?.value ?? initialEquity);
  const change = initialEquity === 0 ? null : finalEquity / initialEquity - 1;

  useEffect(() => {
    const element = host.current;
    if (element === null) return;

    const chart = createChart(element, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: "#9eb1a5",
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
      handleScroll: { mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true },
      handleScale: { axisPressedMouseMove: { time: true, price: true }, mouseWheel: true, pinch: true },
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

    const releaseTypography = bindChartTypography(chart, element);
    const series = chart.addSeries(AreaSeries, {
      lineColor: LINE,
      topColor: "rgba(182, 243, 74, 0.2)",
      bottomColor: "rgba(182, 243, 74, 0.01)",
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerRadius: 4,
      crosshairMarkerBackgroundColor: LINE,
      crosshairMarkerBorderColor: "#06130f",
    });

    chartRef.current = chart;
    seriesRef.current = series;
    markersRef.current = createSeriesMarkers(series, []);

    chart.subscribeCrosshairMove((param) => {
      if (param.time === undefined || param.point === undefined) {
        setHover(null);
        return;
      }
      const data = param.seriesData.get(series) as { value?: number } | undefined;
      setHover({ ts: Number(param.time), value: data?.value ?? null });
    });

    const recomputeSplits = () => {
      const current = boundariesRef.current;
      if (current.length === 0) {
        setMarks([]);
        setHoldoutFrom(null);
        return;
      }
      const timeScale = chart.timeScale();
      const next: SplitMark[] = [];
      for (const boundary of current) {
        const x = timeScale.timeToCoordinate(boundary.ts as UTCTimestamp);
        if (x !== null) next.push({ x, label: boundary.label });
      }
      setMarks(next);

      const holdout = current.find((boundary) => boundary.label === "Out of sample");
      const from = holdout === undefined ? null : timeScale.timeToCoordinate(holdout.ts as UTCTimestamp);
      setHoldoutFrom(from);
    };

    chart.timeScale().subscribeVisibleTimeRangeChange(recomputeSplits);
    const observer = new ResizeObserver(() => recomputeSplits());
    observer.observe(element);
    recomputeSplits();

    return () => {
      releaseTypography();
      observer.disconnect();
      baselineRef.current = null;
      markersRef.current = null;
      seriesRef.current = null;
      chartRef.current = null;
      chart.remove();
    };
  }, []);

  useEffect(() => {
    const series = seriesRef.current;
    if (series === null) return;
    if (baselineRef.current === null) {
      baselineRef.current = series.createPriceLine({
        price: initialEquity,
        color: "rgba(241,245,242,0.28)",
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        axisLabelVisible: true,
        title: "Start",
      });
      return;
    }
    baselineRef.current.applyOptions({ price: initialEquity });
  }, [initialEquity]);

  useEffect(() => {
    const chart = chartRef.current;
    const series = seriesRef.current;
    if (chart === null || series === null) return;
    if (points.length === 0) {
      series.setData([]);
      markersRef.current?.setMarkers([]);
      return;
    }

    const frameChanged = frameRef.current !== runId;
    const previous = chart.timeScale().getVisibleRange();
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
    markersRef.current?.setMarkers(markers);

    if (frameChanged) {
      chart.timeScale().fitContent();
      frameRef.current = runId;
      setRange("all");
      return;
    }

    if (previous !== null) {
      try {
        chart.timeScale().setVisibleRange(previous);
      } catch {
        chart.timeScale().fitContent();
      }
    }
  }, [points, trades, runId]);

  function chooseRange(id: string) {
    setRange(id);
    const chart = chartRef.current;
    if (chart === null) return;
    const target = ranges?.find((candidate) => candidate.id === id);
    if (target === undefined || id === "all") {
      chart.timeScale().fitContent();
      return;
    }
    try {
      chart.timeScale().setVisibleRange({
        from: target.from as UTCTimestamp,
        to: target.to as UTCTimestamp,
      });
    } catch {
      chart.timeScale().fitContent();
    }
  }

  const hoveredChange = hover !== null && hover.value !== null && initialEquity !== 0 ? hover.value / initialEquity - 1 : null;

  return (
    <div>
      {compact ? null : (
        <div className="flex flex-wrap items-center justify-between gap-2 px-1 pb-2">
          <div className="flex flex-wrap items-center gap-1" role="group" aria-label="Equity range">
            {(ranges ?? []).map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => chooseRange(item.id)}
                aria-pressed={range === item.id}
                className={[
                  "min-h-8 rounded-full px-2.5 text-[11px] font-medium transition-colors",
                  range === item.id ? "bg-surface-3 text-ink" : "text-muted hover:bg-surface-2 hover:text-ink",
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
                    <span className={hoveredChange !== null && hoveredChange < 0 ? "text-neg" : "text-pos"}>
                      {" "}
                      {hoveredChange === null ? "" : formatPercent(hoveredChange)}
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
          aria-label="Marked account equity curve with trade exits and split boundaries"
          className={compact ? "h-[190px] w-full" : "chart-in h-[280px] w-full sm:h-[320px] 2xl:h-[340px]"}
        />

        {points.length === 0 ? (
          <div className="pointer-events-none absolute inset-0 grid place-items-center">
            <p className="max-w-[38ch] text-center text-[11px] leading-5 text-faint">
              This run has no marked equity points, so there is no curve to draw.
            </p>
          </div>
        ) : null}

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

      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 px-1 pt-1 text-[10px] leading-4 text-faint">
        <span className="tnum">
          Start <span className="text-muted">{formatUsd(initialEquity)}</span>
          {" · "}
          Now <span className="text-ink">{formatUsd(finalEquity)}</span>
          {change === null ? null : (
            <span className={change < 0 ? "text-neg" : "text-pos"}> {formatPercent(change)}</span>
          )}
        </span>
        <span>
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
        </span>
      </div>
    </div>
  );
}
