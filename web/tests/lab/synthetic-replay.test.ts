import { describe, expect, it } from "vitest";

import { DEFAULT_SYNTHETIC_VISIBILITY, reachedFormations, reachedSynthetic, relevantFormations, visibleSyntheticOverlays } from "@/lib/charts/synthetic-replay";
import type { FormationEvent, SyntheticEvent, SyntheticExperiment } from "@/lib/contract/synthetic";

const first = { kind: "high" as const, index: 2, timestamp: 1800, price: 110, confirmed_index: 4, known_at_ts: 4500 };
const second = { ...first, index: 6, timestamp: 5400, price: 108, confirmed_index: 8, known_at_ts: 8100 };
const confirmed: SyntheticEvent = { id: "pattern:confirmed", pattern_id: "pattern", candle_index: 8, candle_ts: 7200,
  known_at_ts: 8100, previous_state: null, state: "confirmed", reason: "twoConfirmedSwingHighs", boundary: { first, second },
  boundary_price: 107, threshold_price: 107.107, detected_at_ts: 8100, confirmed_at_ts: 8100,
  detector_version: "test", config_fingerprint: "test" };
const breakout: SyntheticEvent = { ...confirmed, id: "pattern:breakout", candle_index: 10, candle_ts: 9000,
  known_at_ts: 9900, previous_state: "confirmed", state: "breakout", boundary_price: 106 };
function experiment(): SyntheticExperiment {
  return { schema: "synthetic-experiment/v1", manifest: { display_timeframe: "15m" },
    candles: Array.from({ length: 300 }, (_, index) => ({ ts: index * 900, o: 100, h: 120, l: 90, c: 100, v: 10, flags: 0 })),
    ground_truth: [{ id: "truth", pattern_id: "resistance", family: "test", scenario: "clean", polarity: "positive", start_index: 0,
      end_index: 12, anchor_indices: [2, 6], anchor_prices: [110, 108], identifiable_index: 6, confirmation_index: 8,
      breakout_index: 10, invalidation_index: null, expected_rejection: null }],
    predictions: { detector_version: "test", config_fingerprint: "test", pivots: [first, second], events: [confirmed, breakout] },
    evaluation: null, audit: null, coverage: { version: "test", hash: "test", total: 0, fully_supported: 0, partial: 0, patterns: [] }, limitations: [] };
}

describe("synthetic reached-only playback", () => {
  it("never exposes a formation before its confirmation close", () => {
    // #given / #when
    const reached = reachedSynthetic(experiment(), 7);
    // #then
    expect(reached.events).toEqual([]);
  });
  it("only shows confirmed pivots at their known-at close", () => {
    // #given / #when
    const reached = reachedSynthetic(experiment(), 6);
    // #then
    expect(reached.overlays.map(row => row.id)).toEqual(["pivot:high:1800"]);
  });
  it("reveals a breakout exactly at the reached close", () => {
    // #given / #when
    const reached = reachedSynthetic(experiment(), 10);
    // #then
    expect(reached.events.map(event => event.state)).toEqual(["confirmed", "breakout"]);
  });
  it("rewind removes future events and projects only to the cursor", () => {
    // #given / #when
    const reached = reachedSynthetic(experiment(), 8);
    // #then
    expect(reached.overlays.find(row => row.kind === "boundary")?.points.at(-1)?.time).toBe(7200);
  });
  it("freezes terminal boundary geometry rather than extending to later candles", () => {
    // #given / #when
    const reached = reachedSynthetic(experiment(), 20);
    // #then
    expect(reached.overlays.find(row => row.kind === "boundary")?.points.at(-1)).toEqual({ time: 9000, price: 106 });
  });
  it("truth is opt-in and never included in production predictions", () => {
    // #given / #when
    const overlays = visibleSyntheticOverlays(experiment(), 10, { boundaries: true, pivots: true, events: true, truth: false }, "");
    // #then
    expect(overlays.some(row => row.kind === "truth")).toBe(false);
  });
  it("all annotation categories can be hidden without altering results", () => {
    // #given / #when
    const overlays = visibleSyntheticOverlays(experiment(), 10, { boundaries: false, pivots: false, events: false, truth: false }, "");
    // #then
    expect(overlays).toEqual([]);
  });
  it("does not reveal future truth anchors even when evaluation truth is enabled", () => {
    // #given / #when
    const overlays = visibleSyntheticOverlays(experiment(), 5, { boundaries: false, pivots: false, events: false, truth: true }, "");
    // #then
    expect(overlays).toEqual([]);
  });
  it("empty or invalid cursor has no reached detector evidence", () => {
    // #given / #when
    const result = reachedSynthetic(experiment(), -1);
    // #then
    expect(result).toEqual({ events: [], overlays: [] });
  });
});

function formation(id = "triangle"): FormationEvent {
  return { id: `${id}:confirmed`, pattern_id: id, kind: "symmetrical_triangle", family: "triangles", state: "confirmed",
    candle_index: 8, candle_ts: 7200, known_at_ts: 8100, confirmed_at_ts: 8100, reason: "validGeometry",
    quality: "high", score: 90, evidence: { tolerance_price: 1 }, boundaries: [{ role: "resistance", first, second },
      { role: "support", first: { ...first, kind: "low", price: 90 }, second: { ...second, kind: "low", price: 92 } }] };
}

describe("formation presentation, never detector mutation", () => {
  it("defaults to quiet overlays without every swing or invalidated history", () => {
    // #given / #when / #then
    expect([DEFAULT_SYNTHETIC_VISIBILITY.pivots, DEFAULT_SYNTHETIC_VISIBILITY.forming, DEFAULT_SYNTHETIC_VISIBILITY.invalidated]).toEqual([false, false, false]);
  });
  it("suppresses weaker geometrically overlapping candidates", () => {
    // #given
    const strong = formation(); const weak = { ...formation("weak"), score: 60 };
    // #when / #then
    expect(relevantFormations([weak, strong], 10, DEFAULT_SYNTHETIC_VISIBILITY).map(item => item.pattern_id)).toEqual(["triangle"]);
  });
  it("hides provisional candidates unless explicitly enabled", () => {
    // #given
    const forming = { ...formation(), state: "forming" as const, confirmed_at_ts: null };
    // #when / #then
    expect(relevantFormations([forming], 10, DEFAULT_SYNTHETIC_VISIBILITY)).toEqual([]);
  });
  it("does not reveal future formation snapshots", () => {
    // #given
    const data = { ...experiment(), formations: { version: "test", config: {}, events: [formation()] } };
    // #when / #then
    expect(reachedFormations(data, 7)).toEqual([]);
  });
  it("applies label and pattern-family visibility without rewriting evidence", () => {
    // #given
    const data = { ...experiment(), formations: { version: "test", config: {}, events: [formation()] } };
    const original = JSON.stringify(data);
    // #when
    const overlays = visibleSyntheticOverlays(data, 10, { ...DEFAULT_SYNTHETIC_VISIBILITY, labels: false }, "", { family: "triangles", minQuality: "medium", maxPatterns: 3, freshnessBars: 100 });
    // #then
    expect([overlays.map(item => item.label), JSON.stringify(data) === original]).toEqual([["", ""], true]);
  });
  it("keeps only one primary label group for both pattern boundaries", () => {
    // #given
    const data = { ...experiment(), formations: { version: "test", config: {}, events: [formation()] } };
    // #when
    const overlays = visibleSyntheticOverlays(data, 10, DEFAULT_SYNTHETIC_VISIBILITY, "triangle");
    // #then
    expect(overlays.filter(item => item.labelGroup === "triangle")).toHaveLength(2);
  });
  it("removes every formation boundary when chart patterns are hidden", () => {
    // #given
    const data = { ...experiment(), predictions: null, formations: { version: "test", config: {}, events: [formation()] } };
    // #when / #then
    expect(visibleSyntheticOverlays(data, 10, { ...DEFAULT_SYNTHETIC_VISIBILITY, patterns: false }, "")).toEqual([]);
  });
  it("keeps breakout markers independent of hidden pattern lines", () => {
    // #given
    const data = { ...experiment(), predictions: null, formations: { version: "test", config: {}, events: [{ ...formation(), state: "breakout" as const }] } };
    // #when / #then
    expect(visibleSyntheticOverlays(data, 10, { ...DEFAULT_SYNTHETIC_VISIBILITY, patterns: false }, "").map(item => item.kind)).toEqual(["event"]);
  });
  it("does not let a hidden high quality category consume the line budget", () => {
    // #given
    const level = { ...formation("level"), kind: "horizontal_range", family: "levels", score: 60 };
    // #when / #then
    expect(relevantFormations([formation(), level], 10, { ...DEFAULT_SYNTHETIC_VISIBILITY, patterns: false }, { family: "all", minQuality: "medium", maxPatterns: 1, freshnessBars: 100 }).map(item => item.pattern_id)).toEqual(["level"]);
  });
  it("projects an explicitly selected historical snapshot rather than its later event", () => {
    // #given
    const initial = formation();
    const terminal = { ...initial, id: "triangle:breakout", state: "breakout" as const, candle_index: 10, candle_ts: 9000, known_at_ts: 9900 };
    const data = { ...experiment(), predictions: null, formations: { version: "test", config: {}, events: [initial, terminal] } };
    // #when / #then
    expect(visibleSyntheticOverlays(data, 20, DEFAULT_SYNTHETIC_VISIBILITY, "triangle", undefined, initial.id).some(item => item.label.includes("Confirmed") && !item.label.includes("Breakout"))).toBe(true);
  });
  it("keeps terminal snapshots frozen on later playback", () => {
    // #given
    const terminal = { ...formation(), state: "breakout" as const };
    const data = { ...experiment(), predictions: null, formations: { version: "test", config: {}, events: [terminal] } };
    // #when / #then
    expect(visibleSyntheticOverlays(data, 20, DEFAULT_SYNTHETIC_VISIBILITY, "").filter(item => item.kind === "boundary").map(item => item.points.at(-1)?.time)).toEqual([7200, 7200]);
  });
  it("reset data has no retained overlays", () => {
    // #given / #when / #then
    expect(visibleSyntheticOverlays({ ...experiment(), predictions: null }, 10, DEFAULT_SYNTHETIC_VISIBILITY, "")).toEqual([]);
  });
  it("retains a scalar neckline at its actual pivot beyond the former 240-bar cutoff", () => {
    // #given
    const candidate = { ...formation(), kind: "double_top", family: "reversals", evidence: {
      neckline_mode: "singlePivotLevel", neckline_pivots: [{ timestamp: 4500, price: 95 }],
    } };
    const data = { ...experiment(), predictions: null, formations: { version: "test", config: {}, events: [candidate] } };
    // #when
    const line = visibleSyntheticOverlays(data, 299, DEFAULT_SYNTHETIC_VISIBILITY, candidate.pattern_id).find(item => item.id.endsWith(":neckline"));
    // #then
    expect(line?.points).toEqual([{ time: 4500, price: 95 }, { time: 269100, price: 95 }]);
  });
  it("hides confirmed lines independently and restores an older selected terminal geometry", () => {
    // #given
    const event = { ...formation(), state: "breakout" as const };
    const data = { ...experiment(), predictions: null, formations: { version: "test", config: {}, events: [event] } };
    // #when
    const old = visibleSyntheticOverlays(data, 299, DEFAULT_SYNTHETIC_VISIBILITY, event.pattern_id);
    const hidden = visibleSyntheticOverlays(data, 9, { ...DEFAULT_SYNTHETIC_VISIBILITY, confirmed: false }, "");
    // #then
    expect([old[0]?.points[0]?.time, hidden.length]).toEqual([1800, 0]);
  });
  it("marks a provisional scalar neckline as provisional too", () => {
    // #given
    const candidate = { ...formation(), kind: "double_top", state: "forming" as const, evidence: {
      neckline_mode: "singlePivotLevel", neckline_pivots: [{ timestamp: 4500, price: 95 }],
    } };
    const data = { ...experiment(), predictions: null, formations: { version: "test", config: {}, events: [candidate] } };
    // #when / #then
    expect(visibleSyntheticOverlays(data, 10, { ...DEFAULT_SYNTHETIC_VISIBILITY, forming: true }, candidate.pattern_id).find(item => item.id.endsWith(":neckline"))?.provisional).toBe(true);
  });
  it("rejects short unrelated legacy pivot connections without changing production evidence", () => {
    // #given
    const data = experiment();
    // #when / #then
    expect(visibleSyntheticOverlays(data, 8, DEFAULT_SYNTHETIC_VISIBILITY, "")).toEqual([]);
  });
  it("keeps long-history rendering bounded by relevance rather than event count", () => {
    // #given
    const data = experiment();
    data.candles = Array.from({ length: 40000 }, (_, index) => ({ ts: index * 900, o: 100, h: 120, l: 90, c: 100, v: 10, flags: 0 }));
    data.formations = { version: "test", config: {}, events: Array.from({ length: 10000 }, (_, index) => ({ ...formation(String(index)), candle_index: index * 4, candle_ts: index * 3600, known_at_ts: index * 3600 + 900 })) };
    // #when
    const overlays = visibleSyntheticOverlays(data, 39999, DEFAULT_SYNTHETIC_VISIBILITY, "");
    // #then
    expect(overlays.length).toBeLessThanOrEqual(6);
  });
});
