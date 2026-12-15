"use client";

import { AreaSeries, ColorType, createChart, type AreaData, type IChartApi, type ISeriesApi, type Time, type UTCTimestamp } from "lightweight-charts";
import { useEffect, useMemo, useRef } from "react";

import type { ReplayFrame } from "@/lib/contract/replay";
import { bindChartTypography } from "@/lib/charts/typography";

export function ReplayEquityChart({ frames, cursor, onSelect }: { frames: readonly ReplayFrame[]; cursor: number; onSelect?: (frame: number) => void }): React.JSX.Element {
  const host = useRef<HTMLDivElement | null>(null);
  const chart = useRef<IChartApi | null>(null);
  const series = useRef<ISeriesApi<"Area"> | null>(null);
  const rendered = useRef(-1);
  const selection = useRef({ cursor, onSelect });
  const points = useMemo<AreaData<Time>[]>(() => frames.map((frame) => ({ time: frame.ts as UTCTimestamp, value: frame.account.equity_usd })), [frames]);
  const frameByTime = useMemo(() => new Map(frames.map((frame) => [frame.ts, frame.frame_index])), [frames]);
  const reachedCursor = Math.max(-1, Math.min(frames.length - 1, cursor));

  useEffect(() => { selection.current = { cursor: reachedCursor, onSelect }; }, [reachedCursor, onSelect]);

  useEffect(() => {
    const container = host.current;
    if (container === null) return;
    const tokens = getComputedStyle(document.documentElement);
    const accent = tokens.getPropertyValue("--accent").trim();
    const rgb = /^#([0-9a-f]{6})$/i.exec(accent)?.[1];
    const translucent = (alpha: number): string => rgb === undefined ? "transparent"
      : `rgba(${[0, 2, 4].map((offset) => parseInt(rgb.slice(offset, offset + 2), 16)).join(", ")}, ${alpha})`;
    const instance = createChart(container, {
      width: container.clientWidth,
      height: 170,
      layout: { background: { type: ColorType.Solid, color: tokens.getPropertyValue("--surface").trim() }, textColor: tokens.getPropertyValue("--muted").trim(), fontSize: 11, attributionLogo: true },
      grid: { vertLines: { visible: false }, horzLines: { color: tokens.getPropertyValue("--border").trim() } },
      rightPriceScale: { borderVisible: false, scaleMargins: { top: 0.12, bottom: 0.12 } },
      timeScale: { borderVisible: false, timeVisible: true, secondsVisible: false, fixLeftEdge: true, fixRightEdge: true },
      handleScroll: { mouseWheel: false, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false },
      handleScale: { mouseWheel: false, pinch: true, axisPressedMouseMove: { time: true, price: true } },
    });
    const equity = instance.addSeries(AreaSeries, { lineColor: accent, topColor: translucent(0.24), bottomColor: translucent(0.01), lineWidth: 2, priceLineVisible: false, lastValueVisible: true, priceFormat: { type: "price", precision: 2, minMove: 0.01 } });
    const releaseTypography = bindChartTypography(instance, container);
    chart.current = instance;
    series.current = equity;
    rendered.current = -1;
    const select = (event: { time?: Time }): void => {
      if (event.time === undefined) return;
      const index = frameByTime.get(Number(event.time));
      if (index !== undefined && index <= selection.current.cursor) selection.current.onSelect?.(index);
    };
    instance.subscribeClick(select);
    const resize = new ResizeObserver(() => {
      instance.resize(container.clientWidth, container.clientHeight);
      instance.timeScale().fitContent();
    });
    resize.observe(container);
    return () => { releaseTypography(); resize.disconnect(); instance.unsubscribeClick(select); instance.remove(); chart.current = null; series.current = null; rendered.current = -1; };
  }, [frameByTime]);

  useEffect(() => {
    if (series.current === null) return;
    if (reachedCursor === rendered.current + 1 && points[reachedCursor] !== undefined) {
      series.current.update(points[reachedCursor]);
    } else {
      series.current.setData(points.slice(0, reachedCursor + 1));
    }
    rendered.current = reachedCursor;
    chart.current?.timeScale().fitContent();
  }, [points, reachedCursor]);

  return <div ref={host} role="group" tabIndex={frames.length === 0 ? -1 : 0} aria-label={`Historical equity through candle ${reachedCursor + 1}. Select a reached point to navigate. Left and right arrows step the replay. Exact values are in the chart data table.`}
    onKeyDown={(event) => { if (event.target !== event.currentTarget || frames.length === 0 || event.ctrlKey || event.altKey || event.metaKey) return; if (event.key === "ArrowLeft" || event.key === "ArrowRight") { event.preventDefault(); event.stopPropagation(); onSelect?.(Math.max(0, Math.min(frames.length - 1, reachedCursor + (event.key === "ArrowLeft" ? -1 : 1)))); } }}
    className="mt-3 h-[170px] w-full rounded-input focus-visible:ring-2 focus-visible:ring-accent" data-testid="replay-equity-chart" data-reached-count={reachedCursor + 1} />;
}
