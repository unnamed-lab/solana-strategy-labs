"use client";

import { useEffect, useMemo, useRef, useState, type RefObject } from "react";
import type { IChartApi, ISeriesApi, UTCTimestamp } from "lightweight-charts";

import type { PriceCandle } from "@/lib/charts/presentation";
import {
  filterResearchOverlays,
  projectResearchOverlays,
  selectResearchOverlayLabels,
  type ProjectedResearchOverlay,
  type ProjectedOverlayPoint,
  type ResearchOverlay,
  type ResearchOverlayKind,
} from "@/lib/charts/research-overlays";

const EMPTY_OVERLAYS: readonly ResearchOverlay[] = [];
const EMPTY_HIDDEN_KINDS: readonly ResearchOverlayKind[] = [];

const KIND_STYLE: Record<ResearchOverlayKind, { readonly colour: string; readonly dashed: boolean }> = {
  boundary: { colour: "var(--accent)", dashed: false },
  pivot: { colour: "var(--warn)", dashed: false },
  event: { colour: "var(--info)", dashed: false },
  truth: { colour: "var(--pos)", dashed: false },
};

export interface ResearchOverlayLayerProps {
  chart: IChartApi | null;
  priceSeries: ISeriesApi<"Candlestick"> | null;
  host: RefObject<HTMLDivElement | null>;
  candles: readonly PriceCandle[];
  /** Reached-only detector records. Nothing is derived here. */
  overlays?: readonly ResearchOverlay[];
  /** Categories to omit. Used by callers that toggle detector families. */
  hiddenKinds?: readonly ResearchOverlayKind[];
  /** Bumps when layout changes without a data change, such as a pane split. */
  revision?: string;
}

function sameProjectedPoints(left: readonly ProjectedOverlayPoint[], right: readonly ProjectedOverlayPoint[]): boolean {
  return left.length === right.length && left.every((point, index) => {
    const other = right[index];
    return other !== undefined && point.time === other.time && point.price === other.price
      && point.index === other.index && point.x === other.x && point.y === other.y;
  });
}

export function sameProjection(
  left: readonly ProjectedResearchOverlay[],
  right: readonly ProjectedResearchOverlay[],
): boolean {
  if (left.length !== right.length) return false;
  for (let index = 0; index < left.length; index += 1) {
    const previous = left[index];
    const next = right[index];
    if (previous === undefined || next === undefined) return false;
    if (
      previous.id !== next.id ||
      previous.label !== next.label ||
      previous.kind !== next.kind ||
      previous.selected !== next.selected ||
      previous.provisional !== next.provisional ||
      previous.showAnchors !== next.showAnchors ||
      previous.labelGroup !== next.labelGroup ||
      previous.zoneWidth !== next.zoneWidth ||
      previous.sourcePoints !== next.sourcePoints ||
      previous.points.length !== next.points.length
    ) {
      return false;
    }
    if (!sameProjectedPoints(previous.anchorPoints ?? [], next.anchorPoints ?? [])) return false;
    const previousSegments = previous.segments ?? [];
    const nextSegments = next.segments ?? [];
    if (previousSegments.length !== nextSegments.length || previousSegments.some((segment, index) =>
      !sameProjectedPoints(segment, nextSegments[index] ?? []))) return false;
    for (let pointIndex = 0; pointIndex < previous.points.length; pointIndex += 1) {
      const a = previous.points[pointIndex];
      const b = next.points[pointIndex];
      if (a === undefined || b === undefined) return false;
      if (a.time !== b.time || a.price !== b.price || a.index !== b.index || a.x !== b.x || a.y !== b.y) {
        return false;
      }
    }
  }
  return true;
}

/**
 * Additive SVG layer over the price pane. Coordinates come from the chart's own
 * time and price scales, so pan, zoom, resize and a dragged price scale stay
 * aligned. The layer is pointer-events-none and clips to the price pane, so it
 * can never block the chart or draw over oscillator panes.
 */
export function ResearchOverlayLayer({
  chart,
  priceSeries,
  host,
  candles,
  overlays = EMPTY_OVERLAYS,
  hiddenKinds = EMPTY_HIDDEN_KINDS,
  revision = "",
}: ResearchOverlayLayerProps) {
  const [projected, setProjected] = useState<readonly ProjectedResearchOverlay[]>([]);
  const [plot, setPlot] = useState<{ width: number; height: number }>({ width: 0, height: 0 });
  const scheduleRef = useRef<() => void>(() => {});
  const revisionRef = useRef(revision);

  const candleTimes = useMemo(() => candles.map((candle) => candle.ts), [candles]);
  const visibleOverlays = useMemo(
    () => (overlays.length === 0 ? EMPTY_OVERLAYS : filterResearchOverlays(overlays, hiddenKinds)),
    [overlays, hiddenKinds],
  );

  useEffect(() => {
    if (chart === null || priceSeries === null || visibleOverlays.length === 0) {
      scheduleRef.current = () => {};
      const clearFrame = requestAnimationFrame(() => {
        setProjected((previous) => (previous.length === 0 ? previous : []));
        setPlot((previous) =>
          previous.width === 0 && previous.height === 0 ? previous : { width: 0, height: 0 },
        );
      });
      return () => cancelAnimationFrame(clearFrame);
    }

    let cancelled = false;
    let frame: number | null = null;

    const measure = (): void => {
      const pane = chart.paneSize(0);
      const width = Math.max(0, pane.width);
      const height = Math.max(0, pane.height);
      setPlot((previous) =>
        previous.width === width && previous.height === height ? previous : { width, height },
      );
      if (width === 0 || height === 0 || candleTimes.length === 0) {
        setProjected((previous) => (previous.length === 0 ? previous : []));
        return;
      }
      const range = chart.timeScale().getVisibleLogicalRange();
      const timeScale = chart.timeScale();
      const next = projectResearchOverlays(visibleOverlays, {
        candleTimes,
        visibleRange: range === null ? null : { from: range.from, to: range.to },
        timeToCoordinate: (time) => timeScale.timeToCoordinate(time as UTCTimestamp),
        priceToCoordinate: (price) => priceSeries.priceToCoordinate(price),
        plot: { width, height },
      });
      setProjected((previous) => (sameProjection(previous, next) ? previous : next));
    };

    const runMeasure = (): void => {
      try {
        measure();
      } catch {
        // The chart may be disposed between a scheduled frame and its run.
      }
    };

    const schedule = (): void => {
      if (cancelled || frame !== null) return;
      frame = requestAnimationFrame(() => {
        frame = null;
        if (!cancelled) runMeasure();
      });
    };

    scheduleRef.current = schedule;
    schedule();

    const timeScale = chart.timeScale();
    timeScale.subscribeVisibleLogicalRangeChange(schedule);
    timeScale.subscribeVisibleTimeRangeChange(schedule);

    const element = host.current;
    // A price-scale drag changes the vertical mapping without touching the time
    // scale, so pointer and wheel activity schedule a re-projection too.
    element?.addEventListener("pointermove", schedule, { passive: true });
    element?.addEventListener("wheel", schedule, { passive: true });
    element?.addEventListener("pointerup", schedule, { passive: true });
    element?.addEventListener("dblclick", schedule, { passive: true });
    const observer = element === null ? null : new ResizeObserver(schedule);
    if (element !== null) observer?.observe(element);

    return () => {
      cancelled = true;
      if (frame !== null) cancelAnimationFrame(frame);
      scheduleRef.current = () => {};
      timeScale.unsubscribeVisibleLogicalRangeChange(schedule);
      timeScale.unsubscribeVisibleTimeRangeChange(schedule);
      element?.removeEventListener("pointermove", schedule);
      element?.removeEventListener("wheel", schedule);
      element?.removeEventListener("pointerup", schedule);
      element?.removeEventListener("dblclick", schedule);
      observer?.disconnect();
    };
  }, [chart, priceSeries, host, candleTimes, visibleOverlays]);

  useEffect(() => {
    if (revisionRef.current === revision) return;
    revisionRef.current = revision;
    scheduleRef.current();
  }, [revision]);

  if (chart === null || priceSeries === null || plot.width <= 0 || plot.height <= 0) return null;
  if (projected.length === 0) return null;

  const labels = selectResearchOverlayLabels(projected, {
    plotWidth: plot.width,
    plotHeight: plot.height,
  });

  return (
    <svg
      aria-hidden="true"
      data-testid="research-overlay-layer"
      className="pointer-events-none absolute left-0 top-0 z-[1]"
      width={plot.width}
      height={plot.height}
      style={{ overflow: "hidden" }}
    >
      {projected.map((overlay) => {
        const style = KIND_STYLE[overlay.kind];
        const selected = overlay.selected === true;
        return (
          <g
            key={overlay.id}
            data-testid="research-overlay"
            data-overlay-id={overlay.id}
            data-kind={overlay.kind}
            data-source-points={overlay.sourcePoints}
            data-selected={selected ? "true" : undefined}
          >
            {overlay.zoneWidth && overlay.points.length > 1 ? <polyline points={overlay.points.map(p => `${p.x},${p.y}`).join(" ")} stroke={style.colour} strokeWidth={overlay.zoneWidth} opacity={0.14} fill="none" /> : null}
            {overlay.points.length > 1 ? (
              <path
                data-testid="research-overlay-line"
                d={(overlay.segments ?? [overlay.points]).map(segment => segment.map((point, index) => `${index === 0 ? "M" : "L"}${point.x.toFixed(2)},${point.y.toFixed(2)}`).join(" ")).join(" ")}
                fill="none"
                style={{
                  stroke: style.colour,
                  strokeWidth: selected ? 2 : 1.25,
                  strokeOpacity: selected ? 1 : 0.8,
                  strokeDasharray: overlay.provisional || style.dashed ? "4 4" : undefined,
                }}
              />
            ) : null}
            {(overlay.kind === "boundary" || overlay.kind === "truth"
              ? overlay.showAnchors ? overlay.anchorPoints ?? [] : []
              : overlay.points).map((point) => (
              <circle
                key={`${overlay.id}:${point.time}`}
                data-testid="research-overlay-point"
                data-time={point.time}
                data-price={point.price}
                data-index={point.index}
                data-x={point.x.toFixed(2)}
                data-y={point.y.toFixed(2)}
                cx={point.x}
                cy={point.y}
                r={selected ? 3.5 : 2.25}
                style={{
                  fill: style.colour,
                  fillOpacity: selected ? 1 : 0.85,
                  stroke: selected ? "var(--surface)" : undefined,
                  strokeWidth: selected ? 1.5 : undefined,
                }}
              />
            ))}
          </g>
        );
      })}
      {labels.map((label) => (
        <text
          key={label.overlayId}
          data-testid="research-overlay-label"
          className="tnum"
          data-overlay-id={label.overlayId}
          data-selected={label.selected ? "true" : undefined}
          x={label.x}
          y={label.y}
          textAnchor={label.anchor}
          style={{
            fill: label.selected ? "var(--text)" : "var(--muted)",
            fontSize: 10,
            fontWeight: label.selected ? 600 : 500,
            paintOrder: "stroke",
            stroke: "var(--surface)",
            strokeWidth: 3,
            strokeLinejoin: "round",
          }}
        >
          {label.text}
        </text>
      ))}
    </svg>
  );
}
