export interface CalloutPoint {
  id: string;
  x: number;
  y: number;
}

export interface PositionedCallout extends CalloutPoint {
  left: number;
  top: number;
}

const CALLOUT_WIDTH = 132;
const CALLOUT_HEIGHT = 22;
const CALLOUT_GAP = 6;
const CALLOUT_LIMIT = 8;
const Y_OFFSETS = [0, -28, 28, -56, 56, -84, 84] as const;

/** Keep the newest actual fills that fit in the chart without overlapping. */
export function layoutCallouts(
  points: readonly CalloutPoint[],
  bounds: { width: number; height: number },
): PositionedCallout[] {
  const placed: PositionedCallout[] = [];

  for (const point of points.slice(-CALLOUT_LIMIT).reverse()) {
    const left = Math.min(
      Math.max(CALLOUT_GAP, point.x - CALLOUT_WIDTH / 2),
      Math.max(CALLOUT_GAP, bounds.width - CALLOUT_WIDTH - CALLOUT_GAP),
    );
    for (const offset of Y_OFFSETS) {
      const top = Math.min(
        Math.max(CALLOUT_GAP, point.y + offset - CALLOUT_HEIGHT / 2),
        Math.max(CALLOUT_GAP, bounds.height - CALLOUT_HEIGHT - CALLOUT_GAP),
      );
      const overlaps = placed.some(
        (other) =>
          left < other.left + CALLOUT_WIDTH + CALLOUT_GAP &&
          left + CALLOUT_WIDTH + CALLOUT_GAP > other.left &&
          top < other.top + CALLOUT_HEIGHT + CALLOUT_GAP &&
          top + CALLOUT_HEIGHT + CALLOUT_GAP > other.top,
      );
      if (overlaps) continue;
      placed.push({ ...point, left, top });
      break;
    }
  }

  return placed;
}
