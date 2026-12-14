import type { ResearchOverlay } from "@/lib/charts/research-overlays";
import type { PriceCandle } from "@/lib/charts/presentation";
import type { FormationEvent, SyntheticEvent, SyntheticExperiment } from "@/lib/contract/synthetic";

export interface SyntheticVisibility {
  boundaries: boolean; pivots: boolean; events: boolean; truth: boolean;
  supportResistance?: boolean; trendlines?: boolean; patterns?: boolean;
  forming?: boolean; confirmed?: boolean; invalidated?: boolean; labels?: boolean;
}

export const DEFAULT_SYNTHETIC_VISIBILITY: SyntheticVisibility = {
  boundaries: true, pivots: false, events: true, truth: false,
  supportResistance: true, trendlines: true, patterns: true,
  forming: false, confirmed: true, invalidated: false, labels: true,
};

export const PATTERN_NAMES: Readonly<Record<string, string>> = {
  bull_flag: "Bull flag", bear_flag: "Bear flag",
  symmetrical_triangle: "Symmetrical triangle", ascending_triangle: "Ascending triangle",
  descending_triangle: "Descending triangle", rising_wedge: "Rising wedge", falling_wedge: "Falling wedge",
  ascending_channel: "Ascending channel", descending_channel: "Descending channel",
  horizontal_range: "Horizontal support and resistance", horizontal_support: "Support", horizontal_resistance: "Resistance",
  double_top: "Double top", double_bottom: "Double bottom", head_and_shoulders: "Head and shoulders",
  inverse_head_and_shoulders: "Inverse head and shoulders",
  support_trendline: "Support trendline", resistance_trendline: "Resistance trendline",
};

export function patternName(kind: string): string {
  return PATTERN_NAMES[kind] ?? kind.replaceAll("_", " ");
}

export function patternState(state: string): string {
  return state === "breakout" ? "Breakout confirmed" : state.charAt(0).toUpperCase() + state.slice(1);
}

export type ChartAnalysis = Pick<SyntheticExperiment, "manifest" | "predictions" | "formations" | "ground_truth"> & { candles: readonly PriceCandle[] };

export function structureState(event: FormationEvent): string {
  if (event.state === "breakout" && (event.reason === "closeCrossedSupport" || event.evidence.direction === "down")) return "Breakdown confirmed";
  return patternState(event.state);
}

function cutoffAt(data: ChartAnalysis, index: number): number {
  const last = data.candles[index];
  const seconds: Record<string, number> = { "1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400 };
  const interval = Number(data.manifest.seconds ?? seconds[String(data.manifest.display_timeframe)]);
  return last && Number.isFinite(interval) ? last.ts + interval : -1;
}

export function reachedFormations(data: ChartAnalysis, index: number): FormationEvent[] {
  const cutoff = cutoffAt(data, index);
  return data.formations?.events.filter(event => event.candle_index <= index && event.known_at_ts <= cutoff) ?? [];
}

type Boundary = SyntheticEvent["boundary"];

function boundaryPoints(data: ChartAnalysis, index: number, boundary: Boundary, endpoint: number): ResearchOverlay["points"] {
  const { first, second } = boundary;
  if (second.timestamp <= first.timestamp || second.known_at_ts > cutoffAt(data, index)) return [];
  const at = (time: number): number => first.price + (second.price - first.price) * (time - first.timestamp) / (second.timestamp - first.timestamp);
  const start = first.timestamp;
  if (endpoint < start) return [];
  return [...new Set([start, second.timestamp, endpoint].filter(time => time >= start && time <= endpoint))]
    .sort((a, b) => a - b).map(time => ({ time, price: at(time) }));
}

export function reachedSynthetic(data: ChartAnalysis, index: number, includePivots = true): { events: SyntheticEvent[]; overlays: ResearchOverlay[] } {
  const cutoff = cutoffAt(data, index);
  const events = data.predictions?.events.filter(event => event.known_at_ts <= cutoff) ?? [];
  const latest = new Map(events.map(event => [event.pattern_id, event]));
  const overlays: ResearchOverlay[] = [];
  for (const event of latest.values()) {
    const endpoint = event.state === "confirmed" ? data.candles[index]?.ts ?? event.candle_ts : event.candle_ts;
    const points = boundaryPoints(data, index, event.boundary, endpoint);
    if (points.length) overlays.push({ id: event.pattern_id, label: `Resistance · ${patternState(event.state)}`, kind: "boundary", points });
  }
  for (const pivot of includePivots ? data.formations?.pivots ?? data.predictions?.pivots ?? [] : []) {
    if (pivot.known_at_ts <= cutoff) overlays.push({ id: `pivot:${pivot.kind}:${pivot.timestamp}`, label: `Swing ${pivot.kind}`, kind: "pivot", points: [{ time: pivot.timestamp, price: pivot.price }] });
  }
  for (const event of events) {
    if (event.state !== "confirmed") overlays.push({ id: event.id, label: patternState(event.state), kind: "event", points: [{ time: event.candle_ts, price: event.boundary_price }] });
  }
  return { events, overlays };
}

export interface SyntheticRelevance {
  family: string;
  minQuality: "low" | "medium" | "high";
  maxPatterns: number;
  freshnessBars: number;
}
export const DEFAULT_SYNTHETIC_RELEVANCE: SyntheticRelevance = { family: "all", minQuality: "medium", maxPatterns: 3, freshnessBars: 100 };
const QUALITY = { low: 0, medium: 1, high: 2 };

function relevantPrimitive(data: ChartAnalysis, event: SyntheticEvent): boolean {
  const { first, second } = event.boundary;
  if (second.index - first.index < 8 || first.index < 0) return false;
  const bars = data.candles.slice(first.index, event.candle_index + 1);
  if (bars.length < 2) return false;
  const volatility = bars.reduce((total, bar, index) => total + Math.max(bar.h - bar.l,
    Math.abs(bar.h - (bars[index - 1]?.c ?? bar.o)), Math.abs(bar.l - (bars[index - 1]?.c ?? bar.o))), 0) / bars.length;
  const at = (timestamp: number): number => first.price + (second.price - first.price)
    * (timestamp - first.timestamp) / (second.timestamp - first.timestamp);
  const between = bars.filter(bar => bar.ts > first.timestamp && bar.ts < second.timestamp);
  return volatility > 0 && between.some(bar => at(bar.ts) - bar.l >= volatility * 0.5)
    && between.every(bar => bar.h <= at(bar.ts) + volatility * 0.25);
}

/** Presentation-only ranking. All events remain available in the inspector/export. */
export function relevantFormations(events: readonly FormationEvent[], index: number, visibility: SyntheticVisibility,
  options: SyntheticRelevance = DEFAULT_SYNTHETIC_RELEVANCE, selected = ""): FormationEvent[] {
  const latest = [...new Map(events.map(event => [event.pattern_id, event])).values()];
  const candidates = latest.filter(event => {
    const horizontal = event.family === "levels" || event.kind.startsWith("horizontal");
    const linesVisible = visibility.boundaries && (horizontal ? visibility.supportResistance !== false
      : event.family === "trendlines" ? visibility.trendlines !== false : visibility.patterns !== false);
    const markerVisible = visibility.events && (["breakout", "retest"].includes(event.state) || (!!visibility.invalidated && ["invalidated", "expired"].includes(event.state)));
    if (!linesVisible && !markerVisible) return false;
    if (event.pattern_id === selected) return true;
    if (visibility.confirmed === false && ["confirmed", "breakout", "retest"].includes(event.state)) return false;
    if (event.state === "forming" && !visibility.forming) return false;
    if ((event.state === "invalidated" || event.state === "expired") && !visibility.invalidated) return false;
    if (options.family !== "all" && event.family !== options.family) return false;
    if (QUALITY[event.quality] < QUALITY[options.minQuality]) return false;
    return index - event.candle_index <= options.freshnessBars || event.pattern_id === selected;
  }).sort((a, b) => Number(b.pattern_id === selected) - Number(a.pattern_id === selected)
    || b.score - a.score || b.candle_index - a.candle_index || a.pattern_id.localeCompare(b.pattern_id));
  const accepted: FormationEvent[] = [];
  for (const event of candidates) {
    const duplicate = accepted.some(other => {
      const a = event.boundaries; const b = other.boundaries;
      if (a.length !== b.length || a.length === 0) return false;
      return a.every((line, position) => {
        const match = b[position];
        if (!match || line.role !== match.role) return false;
        const span = Math.max(line.second.index, match.second.index) - Math.min(line.first.index, match.first.index);
        const overlap = Math.min(line.second.index, match.second.index) - Math.max(line.first.index, match.first.index);
        const at = (boundary: typeof line, timestamp: number): number => boundary.first.price + (boundary.second.price - boundary.first.price)
          * (timestamp - boundary.first.timestamp) / (boundary.second.timestamp - boundary.first.timestamp);
        const tolerance = Math.max(Number(event.evidence.tolerance_price ?? 0), Number(other.evidence.tolerance_price ?? 0));
        const startTime = Math.max(line.first.timestamp, match.first.timestamp);
        return overlap > span * 0.5
          && Math.abs(at(line, startTime) - at(match, startTime)) <= tolerance
          && Math.abs(at(line, event.candle_ts) - at(match, event.candle_ts)) <= tolerance;
      });
    });
    if (!duplicate) accepted.push(event);
    if (accepted.length >= options.maxPatterns) break;
  }
  return accepted;
}

export function visibleSyntheticOverlays(data: ChartAnalysis, index: number, visibility: SyntheticVisibility, selected: string,
  relevance: SyntheticRelevance = DEFAULT_SYNTHETIC_RELEVANCE, snapshotId = ""): ResearchOverlay[] {
  const reached = reachedSynthetic(data, index, visibility.pivots);
  const latest = new Map(reached.events.map(event => [event.pattern_id, event]));
  const primitiveIds = [...latest.values()].filter(event =>
    ((visibility.confirmed !== false && (event.state === "confirmed" || event.state === "breakout")) || (visibility.invalidated && ["expired", "invalidated"].includes(event.state)))
    && ((visibility.events && (event.state === "breakout" || !!visibility.invalidated))
      || (visibility.boundaries && (event.boundary.first.price === event.boundary.second.price
        ? visibility.supportResistance !== false : visibility.trendlines !== false)))
    && (index - event.candle_index <= relevance.freshnessBars || event.pattern_id === selected)
    && (event.pattern_id === selected || relevantPrimitive(data, event)))
    .sort((a, b) => Number(b.pattern_id === selected) - Number(a.pattern_id === selected) || b.candle_index - a.candle_index)
    .slice(0, 1).map(event => event.pattern_id);
  const overlays = reached.overlays.filter(overlay => {
    if (overlay.kind === "pivot") return visibility.pivots;
    const event = latest.get(overlay.kind === "boundary" ? overlay.id : overlay.id.replace(/:[^:]+$/, ""));
    if (!event || !primitiveIds.includes(event.pattern_id) || relevance.family !== "all") return false;
    if (overlay.kind === "event") return visibility.events && (event.state === "breakout" || !!visibility.invalidated);
    return visibility.boundaries && (event.boundary.first.price === event.boundary.second.price
      ? visibility.supportResistance !== false : visibility.trendlines !== false);
  }).map(overlay => ({ ...overlay, label: visibility.labels === false ? "" : overlay.label, selected: overlay.id === selected }));

  const formationEvents = reachedFormations(data, index);
  const snapshot = formationEvents.find(event => event.id === snapshotId && event.pattern_id === selected);
  const formations = relevantFormations(snapshot ? formationEvents.filter(event => event.pattern_id !== selected).concat(snapshot) : formationEvents,
    index, visibility, relevance, selected);
  for (const event of formations) {
    const horizontal = event.family === "levels" || event.kind.startsWith("horizontal");
    const linesVisible = visibility.boundaries && (horizontal ? visibility.supportResistance !== false
      : event.family === "trendlines" ? visibility.trendlines !== false : visibility.patterns !== false);
    const endpoint = event.reason === "dataGap" ? data.candles[event.candle_index - 1]?.ts ?? event.candle_ts : snapshot?.id === event.id ? event.candle_ts : ["forming", "confirmed"].includes(event.state) ? data.candles[index]?.ts ?? event.candle_ts : event.candle_ts;
    for (const [position, boundary] of event.boundaries.entries()) {
      if (!linesVisible) continue;
      const points = boundaryPoints(data, index, boundary, endpoint);
      if (points.length) overlays.push({ id: `${event.pattern_id}:${boundary.role}:${position}`, label: visibility.labels === false ? "" : `${patternName(event.kind)} · ${structureState(event)}`,
        tolerance: horizontal ? Number(event.evidence.tolerance_price) : undefined,
        labelGroup: event.pattern_id, kind: "boundary", points, selected: selected === event.pattern_id, provisional: event.state === "forming" });
      if (selected === event.pattern_id && visibility.pivots) {
        for (const anchor of [boundary.first, boundary.second]) overlays.push({ id: `${event.pattern_id}:anchor:${anchor.timestamp}:${anchor.kind}`, label: "", kind: "pivot", points: [{ time: anchor.timestamp, price: anchor.price }], selected: true });
      }
    }
    // A double has only one opposing pivot. Its explicit scalar neckline is a
    // horizontal level, never a fabricated second swing anchor.
    if (linesVisible && event.evidence.neckline_mode === "singlePivotLevel") {
      const pivots = event.evidence.neckline_pivots;
      const first = Array.isArray(pivots) ? pivots[0] as unknown : null;
      if (typeof first === "object" && first !== null && "timestamp" in first && "price" in first
        && typeof first.timestamp === "number" && typeof first.price === "number" && first.timestamp <= endpoint) {
        const start = first.timestamp;
        if (start <= endpoint) overlays.push({ id: `${event.pattern_id}:neckline`, label: "", kind: "boundary",
          points: [{ time: start, price: first.price }, { time: endpoint, price: first.price }], selected: selected === event.pattern_id,
          provisional: event.state === "forming" });
      }
    }
    if (visibility.events && (["breakout", "retest"].includes(event.state) || (visibility.invalidated && ["invalidated", "expired"].includes(event.state)))) {
      const candle = data.candles[event.candle_index];
      if (candle) overlays.push({ id: event.id, label: visibility.labels === false ? "" : structureState(event), kind: "event", points: [{ time: candle.ts, price: candle.c }], selected: selected === event.pattern_id });
    }
  }
  if (visibility.truth) for (const item of data.ground_truth) {
    if (item.identifiable_index === null || Math.max(item.identifiable_index, item.confirmation_index ?? item.end_index) > index) continue;
    const points = item.anchor_indices.flatMap((anchor, position) => {
      const bar = data.candles[anchor]; const price = item.anchor_prices[position];
      return bar && price !== undefined && anchor <= index ? [{ time: bar.ts, price }] : [];
    });
    if (points.length) overlays.push({ id: `truth:${item.id}`, label: visibility.labels === false ? "" : "Ground truth (evaluation only)", kind: "truth", points, selected: false });
  }
  return overlays;
}
