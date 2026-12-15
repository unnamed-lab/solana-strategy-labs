"use client";

import { useId, useMemo, useRef, useState } from "react";

export interface AreaPoint {
  /** Seconds; used only for labels, so any evenly spaced value works. */
  ts: number;
  value: number;
}

interface AreaChartProps {
  points: readonly AreaPoint[];
  height?: number;
  /** Draws a second, quieter line, e.g. buy and hold. */
  compare?: readonly AreaPoint[];
  compareLabel?: string;
  seriesLabel?: string;
  formatValue: (value: number) => string;
  formatTick: (value: number) => string;
  formatTime: (ts: number) => string;
  /** Vertical dividers with a label, e.g. train / validation / out of sample. */
  bands?: readonly { start: number; end: number; label: string }[];
  className?: string;
  tickCount?: number;
}

function extent(values: readonly number[]): { min: number; max: number } {
  let min = Number.POSITIVE_INFINITY;
  let max = Number.NEGATIVE_INFINITY;
  for (const value of values) {
    if (value < min) min = value;
    if (value > max) max = value;
  }
  if (!Number.isFinite(min) || !Number.isFinite(max)) return { min: 0, max: 1 };
  if (min === max) {
    const pad = Math.abs(min) * 0.01 || 1;
    return { min: min - pad, max: max + pad };
  }
  const pad = (max - min) * 0.08;
  return { min: min - pad, max: max + pad };
}

/**
 * A plain SVG area chart. No chart library, so the equity curve, the sparkline
 * in a table cell and the mini chart in a detail rail all agree on scale and
 * the bundle stays small. Hovering shows the value at that point.
 */
export function AreaChart({
  points,
  height = 190,
  compare,
  compareLabel = "Buy & Hold",
  seriesLabel = "Equity",
  formatValue,
  formatTick,
  formatTime,
  bands,
  className,
  tickCount = 5,
}: AreaChartProps) {
  const gradientId = useId().replace(/[:]/g, "");
  const plotRef = useRef<SVGSVGElement | null>(null);
  const [hover, setHover] = useState<{ index: number; left: number } | null>(null);

  const W = 1000;
  const H = 300;

  const geometry = useMemo(() => {
    if (points.length < 2) return null;

    const values = points.map((p) => p.value);
    const compareValues = compare?.map((p) => p.value) ?? [];
    const { min, max } = extent([...values, ...compareValues]);
    const span = max - min || 1;

    const x = (index: number) => (index / (points.length - 1)) * W;
    const y = (value: number) => H - ((value - min) / span) * H;

    const line = points.map((p, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(2)} ${y(p.value).toFixed(2)}`).join(" ");
    const area = `${line} L${W} ${H} L0 ${H} Z`;

    const compareLine =
      compare && compare.length > 1
        ? compare
            .map((p, i) => {
              const cx = (i / (compare.length - 1)) * W;
              return `${i === 0 ? "M" : "L"}${cx.toFixed(2)} ${y(p.value).toFixed(2)}`;
            })
            .join(" ")
        : null;

    const ticks = Array.from({ length: tickCount }, (_, i) => min + (span / (tickCount - 1)) * i);

    return { line, area, compareLine, ticks, min, max, span, y };
  }, [points, compare, tickCount]);

  if (geometry === null) {
    return (
      <div
        className="grid place-items-center rounded-[10px] border border-dashed border-line text-[12px] text-faint"
        style={{ height }}
      >
        Not enough points to draw a curve.
      </div>
    );
  }

  const first = points[0];
  const last = points[points.length - 1];
  const hovered = hover === null ? null : points[hover.index];

  return (
    <div className={className}>
      <div className="flex gap-2">
        <div
          className="flex shrink-0 flex-col justify-between pb-5 pr-1 text-right text-[10.5px] leading-none text-faint tnum"
          style={{ height }}
        >
          {[...geometry.ticks].reverse().map((tick) => (
            <span key={tick}>{formatTick(tick)}</span>
          ))}
        </div>

        <div className="relative min-w-0 flex-1">
          <svg
            ref={plotRef}
            viewBox={`0 0 ${W} ${H}`}
            preserveAspectRatio="none"
            style={{ height: height - 20 }}
            className="block w-full touch-none"
            role="img"
            aria-label={`${seriesLabel} from ${first ? formatTime(first.ts) : ""} to ${last ? formatTime(last.ts) : ""}`}
            onPointerMove={(event) => {
              const rect = event.currentTarget.getBoundingClientRect();
              const fraction = Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width));
              const index = Math.round(fraction * (points.length - 1));
              setHover({ index, left: fraction * 100 });
            }}
            onPointerLeave={() => setHover(null)}
          >
            <defs>
              <linearGradient id={`area-${gradientId}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#a9ef4a" stopOpacity="0.26" />
                <stop offset="100%" stopColor="#a9ef4a" stopOpacity="0.01" />
              </linearGradient>
            </defs>

            {bands?.map((band) => {
              const startIndex = points.findIndex((p) => p.ts >= band.start);
              const endIndex = points.findIndex((p) => p.ts >= band.end);
              const x1 = startIndex < 0 ? 0 : (startIndex / Math.max(1, points.length - 1)) * W;
              const x2 = endIndex < 0 ? W : (endIndex / Math.max(1, points.length - 1)) * W;
              return (
                <g key={band.label}>
                  <rect
                    x={x1}
                    y={0}
                    width={Math.max(1, x2 - x1)}
                    height={H}
                    fill="#ffffff"
                    fillOpacity="0.018"
                  />
                  <line
                    x1={x1}
                    y1={0}
                    x2={x1}
                    y2={H}
                    stroke="#2a4a36"
                    strokeWidth="1"
                    strokeDasharray="4 4"
                    vectorEffect="non-scaling-stroke"
                  />
                </g>
              );
            })}

            {geometry.ticks.map((tick) => {
              const yPos = geometry.y(tick);
              return (
                <line
                  key={tick}
                  x1={0}
                  y1={yPos}
                  x2={W}
                  y2={yPos}
                  stroke="#ffffff"
                  strokeOpacity="0.05"
                  strokeWidth="1"
                  vectorEffect="non-scaling-stroke"
                />
              );
            })}

            <path d={geometry.area} fill={`url(#area-${gradientId})`} />
            {geometry.compareLine ? (
              <path
                d={geometry.compareLine}
                fill="none"
                stroke="#8b9d92"
                strokeOpacity="0.75"
                strokeWidth="1.5"
                strokeDasharray="5 4"
                vectorEffect="non-scaling-stroke"
              />
            ) : null}
            <path
              d={geometry.line}
              fill="none"
              stroke="#a9ef4a"
              strokeWidth="1.8"
              vectorEffect="non-scaling-stroke"
              strokeLinejoin="round"
            />

            {hover ? (
              <line
                x1={(hover.left / 100) * W}
                y1={0}
                x2={(hover.left / 100) * W}
                y2={H}
                stroke="#a9ef4a"
                strokeOpacity="0.45"
                strokeWidth="1"
                vectorEffect="non-scaling-stroke"
              />
            ) : null}
          </svg>

          {hover && hovered ? (
            <div
              className="pointer-events-none absolute top-1 z-10 -translate-x-1/2 rounded-lg border border-line bg-[#06130e] px-2.5 py-1.5 text-[11px] shadow-xl shadow-black/50"
              style={{ left: `${hover.left}%` }}
            >
              <p className="tnum whitespace-nowrap text-[10px] text-faint">{formatTime(hovered.ts)}</p>
              <p className="tnum whitespace-nowrap text-[12px] text-ink">{formatValue(hovered.value)}</p>
            </div>
          ) : null}

          <div className="mt-1.5 flex justify-between text-[10.5px] text-faint">
            {[0, 1, 2, 3, 4].map((step) => {
              const index = Math.round((step / 4) * (points.length - 1));
              const point = points[index];
              return (
                <span key={step} className="tnum">
                  {point ? formatTime(point.ts) : ""}
                </span>
              );
            })}
          </div>
        </div>
      </div>

      <div className="mt-2 flex flex-wrap items-center gap-4 pl-10 text-[11px] text-muted">
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden className="h-[2px] w-4 rounded-full bg-accent" />
          {seriesLabel}
        </span>
        {geometry.compareLine ? (
          <span className="inline-flex items-center gap-1.5">
            <span aria-hidden className="h-[2px] w-4 rounded-full bg-[#8b9d92]" />
            {compareLabel}
          </span>
        ) : null}
        {bands?.map((band) => (
          <span key={band.label} className="inline-flex items-center gap-1.5 text-faint">
            <span aria-hidden className="h-2.5 w-px bg-line-strong" />
            {band.label}
          </span>
        ))}
      </div>
    </div>
  );
}
