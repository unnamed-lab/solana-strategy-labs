import type { EquityPoint } from "@/lib/contract";

/**
 * Display windows over one run's marked equity. A range only changes what the
 * chart shows; it never recomputes or filters the result the figures came from.
 */

export interface EquityRange {
  id: string;
  label: string;
  from: number;
  to: number;
}

/** The three fields a range needs from a split segment. */
export interface EquitySegment {
  name: string;
  start_ts: number;
  end_ts: number;
}

const WINDOWS = [
  { id: "1d", label: "1D", seconds: 86_400 },
  { id: "1w", label: "1W", seconds: 604_800 },
  { id: "1m", label: "1M", seconds: 2_592_000 },
] as const;

export function equityRanges(args: {
  equity: readonly EquityPoint[];
  startTs: number | null;
  endTs: number | null;
  segments?: readonly EquitySegment[] | null;
}): EquityRange[] {
  const { equity, startTs, endTs, segments } = args;
  const first = equity[0]?.ts ?? startTs ?? 0;
  const lastPoint = equity[equity.length - 1]?.ts ?? endTs ?? first;
  const span = Math.max(0, lastPoint - first);

  const ranges: EquityRange[] = [{ id: "all", label: "All", from: first, to: lastPoint }];

  for (const window of WINDOWS) {
    // A window the run is shorter than would draw the same view as All, which
    // makes the control a lie. Only offer it when it selects something.
    if (span > window.seconds) {
      ranges.push({ id: window.id, label: window.label, from: lastPoint - window.seconds, to: lastPoint });
    }
  }

  for (const segment of segments ?? []) {
    ranges.push({
      id: segment.name,
      label:
        segment.name === "outOfSample"
          ? "Out of sample"
          : segment.name === "train"
            ? "Train"
            : "Validation",
      from: segment.start_ts,
      to: segment.end_ts,
    });
  }

  return ranges;
}
