import type { IChartApi, IPrimitivePaneRenderer, ISeriesApi, ISeriesPrimitive, Time, UTCTimestamp } from "lightweight-charts";

export interface BandPoint { time: number; upper: number; lower: number }

/** Pair exact timestamps only; unavailable samples split the fill rather than bridging gaps. */
export function bandSegments(
  upper: readonly { time: number; value: number }[],
  lower: readonly { time: number; value: number }[],
  intervalSeconds: number,
): BandPoint[][] {
  const lows = new Map(lower.map((point) => [point.time, point.value]));
  const segments: BandPoint[][] = [];
  let segment: BandPoint[] = [];
  for (const point of upper) {
    const low = lows.get(point.time);
    if (low === undefined || !Number.isFinite(low) || !Number.isFinite(point.value) || point.value < low) {
      if (segment.length > 0) segments.push(segment);
      segment = [];
      continue;
    }
    const previous = segment[segment.length - 1];
    if (previous !== undefined && point.time - previous.time !== intervalSeconds) {
      segments.push(segment); segment = [];
    }
    segment.push({ time: point.time, upper: point.value, lower: low });
  }
  if (segment.length > 0) segments.push(segment);
  return segments;
}

/** Draw below series, at low opacity; never use an area-to-zero fill over candles. */
export function bandFillPrimitive(
  chart: IChartApi,
  price: ISeriesApi<"Candlestick">,
  segments: readonly (readonly BandPoint[])[],
  colour: string,
): ISeriesPrimitive<Time> {
  const renderer: IPrimitivePaneRenderer = {
    draw(target) {
      target.useMediaCoordinateSpace(({ context }) => {
        context.save();
        context.fillStyle = colour;
        context.globalAlpha = 0.06;
        for (const segment of segments) {
          const points = segment.map((point) => ({
            x: chart.timeScale().timeToCoordinate(point.time as UTCTimestamp),
            upper: price.priceToCoordinate(point.upper), lower: price.priceToCoordinate(point.lower),
          }));
          if (points.length < 2 || points.some((point) => point.x === null || point.upper === null || point.lower === null)) continue;
          context.beginPath();
          points.forEach((point, index) => { if (index === 0) context.moveTo(point.x ?? 0, point.upper ?? 0); else context.lineTo(point.x ?? 0, point.upper ?? 0); });
          for (const point of [...points].reverse()) context.lineTo(point.x ?? 0, point.lower ?? 0);
          context.closePath(); context.fill();
        }
        context.restore();
      });
    },
  };
  return { paneViews: () => [{ zOrder: () => "bottom", renderer: () => renderer }] };
}
