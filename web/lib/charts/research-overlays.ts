/**
 * Additive detector overlays for the shared price chart.
 *
 * The lead supplies reached-only records. This module never derives signals,
 * never fills gaps and never extrapolates a line past the last reached candle.
 * A point survives only when its timestamp is present in the loaded candles.
 *
 * Mapping is pure: the caller injects the chart's own coordinate functions so
 * the conversion can be tested without a browser.
 */

export type ResearchOverlayKind = "boundary" | "pivot" | "event" | "truth";

export const RESEARCH_OVERLAY_KINDS: readonly ResearchOverlayKind[] = [
  "boundary",
  "pivot",
  "event",
  "truth",
];

export interface ResearchOverlayPoint {
  readonly time: number;
  readonly price: number;
}

export interface ResearchOverlay {
  readonly id: string;
  readonly label: string;
  readonly kind: ResearchOverlayKind;
  readonly points: readonly ResearchOverlayPoint[];
  readonly selected?: boolean;
  readonly provisional?: boolean;
  readonly showAnchors?: boolean;
  readonly labelGroup?: string;
  readonly tolerance?: number;
}

export interface VisibleLogicalRange {
  readonly from: number;
  readonly to: number;
}

export interface PlotBounds {
  readonly width: number;
  readonly height: number;
}

export interface ResearchOverlayProjectionInput {
  /** Every loaded candle timestamp, in series order. */
  readonly candleTimes: readonly number[];
  /** Logical range from the chart's time scale. `null` skips the range gate. */
  readonly visibleRange: VisibleLogicalRange | null;
  readonly timeToCoordinate: (time: number) => number | null;
  readonly priceToCoordinate: (price: number) => number | null;
  readonly plot: PlotBounds;
}

export interface ProjectedOverlayPoint extends ResearchOverlayPoint {
  /** Index of the matching candle, so a caller can align with other layers. */
  readonly index: number;
  /** Chart pixel coordinate, already clamped to the visible plot. */
  readonly x: number;
  readonly y: number;
}

export interface ProjectedResearchOverlay extends Omit<ResearchOverlay, "points"> {
  readonly points: readonly ProjectedOverlayPoint[];
  readonly anchorPoints?: readonly ProjectedOverlayPoint[];
  readonly segments?: readonly (readonly ProjectedOverlayPoint[])[];
  /** How many records the caller supplied before any filtering. */
  readonly sourcePoints: number;
  readonly zoneWidth?: number;
}

export interface ResearchOverlayLabel {
  readonly overlayId: string;
  readonly text: string;
  readonly x: number;
  readonly y: number;
  readonly anchor: "start" | "end";
  readonly selected: boolean;
}

/**
 * Keep only points whose timestamp exists in the loaded candles, in strict
 * chronological order. A repeated timestamp keeps its first record. Values that
 * are not finite or not integer Unix seconds are refused rather than guessed.
 */
export function orderedReachedPoints(
  points: readonly ResearchOverlayPoint[],
  candleTimes: ReadonlySet<number>,
): ResearchOverlayPoint[] {
  const seen = new Set<number>();
  const reached: ResearchOverlayPoint[] = [];
  for (const point of points) {
    if (!Number.isInteger(point.time) || point.time < 0) continue;
    if (!Number.isFinite(point.price)) continue;
    if (!candleTimes.has(point.time)) continue;
    if (seen.has(point.time)) continue;
    seen.add(point.time);
    reached.push({ time: point.time, price: point.price });
  }
  return reached.sort((left, right) => left.time - right.time);
}

/**
 * Remove hidden categories and duplicate identities. Overlays with no points
 * are kept out of the DOM later by the projector.
 */
export function filterResearchOverlays(
  overlays: readonly ResearchOverlay[],
  hiddenKinds: readonly ResearchOverlayKind[] = [],
): ResearchOverlay[] {
  const hidden = new Set<ResearchOverlayKind>(hiddenKinds);
  const seen = new Set<string>();
  const visible: ResearchOverlay[] = [];
  for (const overlay of overlays) {
    if (hidden.has(overlay.kind)) continue;
    if (overlay.id === "" || seen.has(overlay.id)) continue;
    seen.add(overlay.id);
    visible.push(overlay);
  }
  return visible;
}

function withinVisibleRange(index: number, range: VisibleLogicalRange | null): boolean {
  if (range === null) return true;
  if (!Number.isFinite(range.from) || !Number.isFinite(range.to)) return true;
  // Lightweight-charts exposes fractional logical bounds. Half a bar of slack
  // keeps a partially visible candle labelable; the pixel clip is the real gate.
  return index >= range.from - 0.5 && index <= range.to + 0.5;
}

/**
 * Map reached points to chart pixels using the real time and price scale. Points
 * are dropped when the coordinate is null, non-finite, negative, or outside the
 * plot. Zero is a valid plot coordinate and is never treated as "missing".
 */
export function projectResearchOverlays(
  overlays: readonly ResearchOverlay[],
  input: ResearchOverlayProjectionInput,
): ProjectedResearchOverlay[] {
  const { candleTimes, visibleRange, timeToCoordinate, priceToCoordinate, plot } = input;
  if (candleTimes.length === 0 || plot.width <= 0 || plot.height <= 0) return [];

  const indexByTime = new Map<number, number>();
  for (const [index, time] of candleTimes.entries()) {
    if (!indexByTime.has(time)) indexByTime.set(time, index);
  }
  const known = new Set(indexByTime.keys());
  const projected: ProjectedResearchOverlay[] = [];

  for (const overlay of overlays) {
    const anchors = orderedReachedPoints(overlay.points, known);
    // A line must survive zooming inside its two defining anchors. Interpolate
    // only at real loaded timestamps, never before/after the supplied segment.
    const reached = (overlay.kind === "boundary" || overlay.kind === "truth") && anchors.length > 1
      ? orderedReachedPoints(anchors.flatMap((left, position) => {
        const right = anchors[position + 1];
        if (!right) return [left];
        return candleTimes.slice(indexByTime.get(left.time), indexByTime.get(right.time)).map(time => ({
          time, price: left.price + (right.price - left.price) * (time - left.time) / (right.time - left.time),
        }));
      }), known)
      : anchors;
    if (reached.length === 0) continue;

    const points: ProjectedOverlayPoint[] = [];
    const isLine = (overlay.kind === "boundary" || overlay.kind === "truth") && reached.length > 1;
    for (const point of reached) {
      const index = indexByTime.get(point.time);
      if (index === undefined || (!isLine && !withinVisibleRange(index, visibleRange))) continue;
      const x = timeToCoordinate(point.time);
      const y = priceToCoordinate(point.price);
      if (x === null || y === null || !Number.isFinite(x) || !Number.isFinite(y)) continue;
      if (!isLine && (x < 0 || y < 0 || x > plot.width || y > plot.height)) continue;
      points.push({ time: point.time, price: point.price, index, x, y });
    }

    if (points.length === 0) continue;
    const anchorTimes = new Set(anchors.map(point => point.time));
    // Clip the stroke, not its samples. Dropping off-screen vertices breaks a
    // perfectly valid line where it crosses the pane between two candles.
    const segments = isLine ? points.flatMap((left, position): ProjectedOverlayPoint[][] => {
      const right = points[position + 1];
      if (!right) return [];
      let lower = 0; let upper = 1;
      const dx = right.x - left.x; const dy = right.y - left.y;
      for (const [p, q] of [[-dx, left.x], [dx, plot.width - left.x], [-dy, left.y], [dy, plot.height - left.y]]) {
        if (p === undefined || q === undefined) return [];
        if (p === 0) { if (q < 0) return []; continue; }
        const ratio = q / p;
        if (p < 0) lower = Math.max(lower, ratio); else upper = Math.min(upper, ratio);
      }
      if (lower > upper) return [];
      const interpolate = (amount: number): ProjectedOverlayPoint => amount === 0 ? left : amount === 1 ? right : ({
        ...left, time: left.time + (right.time - left.time) * amount,
        price: left.price + (right.price - left.price) * amount,
        x: left.x + dx * amount, y: left.y + dy * amount,
      });
      return [[interpolate(lower), interpolate(upper)]];
    }) : undefined;
    const clipped = segments ? segments.flat().filter((point, position, all) => position === 0 || point.x !== all[position - 1]?.x || point.y !== all[position - 1]?.y) : points;
    if (clipped.length === 0) continue;
    const anchor = points[0];
    const edge = anchor && overlay.tolerance ? priceToCoordinate(anchor.price + overlay.tolerance) : null;
    const zoneWidth = anchor && edge !== null ? 2 * Math.abs(anchor.y - edge) : undefined;
    projected.push({ ...overlay, zoneWidth, points: clipped, segments, anchorPoints: points.filter(point => anchorTimes.has(point.time)
      && point.x >= 0 && point.x <= plot.width && point.y >= 0 && point.y <= plot.height), sourcePoints: overlay.points.length });
  }

  return projected;
}

interface LabelOptions {
  readonly plotWidth: number;
  readonly plotHeight: number;
  /** Hard cap on visible labels. Default 4. */
  readonly maxLabels?: number;
  /** Vertical gap that counts as a collision. Default 16 pixels. */
  readonly minVerticalGap?: number;
  /** Approximate rendered label width used for collision and edge checks. */
  readonly labelWidth?: number;
}

/**
 * Label only one point per overlay, preferring the selected overlay and then
 * the most recent reached point. Nearby labels are skipped so the plot stays
 * readable. Labels flip to the left of the point near the right edge and clamp
 * inside the plot.
 */
export function selectResearchOverlayLabels(
  overlays: readonly ProjectedResearchOverlay[],
  options: LabelOptions,
): ResearchOverlayLabel[] {
  const maxLabels = options.maxLabels ?? 4;
  const minVerticalGap = options.minVerticalGap ?? 16;
  const labelWidth = options.labelWidth ?? 120;
  if (maxLabels <= 0 || overlays.length === 0) return [];

  const candidates = overlays.flatMap((overlay) => {
    const last = overlay.points.at(-1);
    if (last === undefined || overlay.label.trim() === "") return [];
    return [{ overlay, point: last }];
  });

  candidates.sort((left, right) => {
    if (left.overlay.selected !== right.overlay.selected) return left.overlay.selected ? -1 : 1;
    return right.point.time - left.point.time;
  });

  const accepted: ResearchOverlayLabel[] = [];
  const acceptedWidths: number[] = [];
  const groups = new Set<string>();
  for (const { overlay, point } of candidates) {
    if (accepted.length >= maxLabels) break;
    if (overlay.labelGroup && groups.has(overlay.labelGroup)) continue;
    // Prefer the side that has room for the estimated label. A point near the
    // right edge flips left; a point near the left edge stays right even when
    // the estimate is slightly wider than the remaining plot.
    const width = options.labelWidth ?? Math.min(options.plotWidth - 4, Math.max(labelWidth, overlay.label.length * 5.5));
    const fitsRight = point.x + 8 + width <= options.plotWidth + 4;
    const fitsLeft = point.x - 8 - width >= -4;
    const anchor: ResearchOverlayLabel["anchor"] = fitsRight || !fitsLeft ? "start" : "end";
    const x = anchor === "start" ? Math.min(point.x + 8, options.plotWidth - width - 2) : Math.max(point.x - 8, width + 2);
    const y = point.y - 8;
    const clampedX = Math.max(2, Math.min(options.plotWidth - 2, x));
    const clampedY = Math.max(10, Math.min(options.plotHeight - 4, y));
    const collides = accepted.some(
      (label, labelIndex) =>
        Math.abs(label.y - clampedY) < minVerticalGap &&
        Math.abs(label.x - clampedX) < Math.max(width, acceptedWidths[labelIndex] ?? labelWidth),
    );
    if (collides) continue;
    if (overlay.labelGroup) groups.add(overlay.labelGroup);
    acceptedWidths.push(width);
    accepted.push({
      overlayId: overlay.id,
      text: overlay.label,
      x: clampedX,
      y: clampedY,
      anchor,
      selected: overlay.selected === true,
    });
  }
  return accepted;
}
