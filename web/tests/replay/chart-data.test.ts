import { describe, expect, it } from "vitest";

import { RunManifestSchema } from "@/lib/contract/manifest";
import {
  type ReplayAccount,
  type ReplayData,
  type ReplayEvent,
  type ReplayFrame,
  type ReplayIndicatorValue,
  type ReplayPosition,
} from "@/lib/contract/replay";
import { StrategySchema } from "@/lib/contract/strategy";
import {
  buildReplayChartIndex,
  clampReplayChartCursor,
  projectReplayCandles,
  projectReplayMarkers,
  projectReplaySeries,
  projectReplaySeriesSegments,
  reachedReplayCandleCount,
  reachedReplayMarkerCounts,
  reachedReplaySampleCount,
  replayChartLabel,
  replayFollowRange,
  replayFocusRange,
  replayLevelsAt,
  replaySampleAt,
  replaySelectedEvent,
  replayTimestampIndex,
  type ReplayChartIndex,
  type ReplayChartSeries,
} from "@/lib/replay/chart-data";
import {
  buildReplayVisualStudy,
  replayIndicatorPalette,
  replayIndicatorShortLabel,
  replayPricePoint,
  replayTimeframeSeconds,
  replayVisibleBars,
} from "@/lib/replay/chart-preferences";

import syntheticRun from "../../fixtures/run-synthetic.json";

// Synthetic projection scenarios, not market data or newly executed strategy results.
const START = 1_788_220_800;
const STEP = 900;
const POOL = "synthetic-pool";
const OTHER = "synthetic-other-pool";
const MANIFEST = RunManifestSchema.parse(syntheticRun.manifest);
const ACCOUNT: ReplayAccount = {
  cash_usd: 10_000, position_usd: 0, equity_usd: 10_000,
  realised_pnl_usd: 0, unrealised_pnl_usd: 0, return_fraction: 0,
  drawdown_fraction: 0, max_drawdown_fraction: 0, fees_usd: 0,
  slippage_usd: 0, financing_usd: 0, completed_trades: 0,
  wins: 0, losses: 0, liquidations: 0, risk_state: "ACTIVE",
};

function frame(index: number, overrides: Partial<ReplayFrame> = {}): ReplayFrame {
  const ts = START + index * STEP;
  return {
    frame_index: index, ts, close_ts: ts + STEP,
    active_candles: [{ pool_id: POOL, index, candle: { ts, o: 100, h: 110, l: 90, c: 102, v: 1_000, flags: 0 } }],
    account: { ...ACCOUNT }, positions: [], pending_signals: [], event_start: 0, event_end: 0, indicator_values: [], ...overrides,
  };
}

function event(seq: number, index: number, kind: string, overrides: Partial<ReplayEvent> = {}): ReplayEvent {
  return {
    id: `event:${seq}`, seq, frame_index: index, ts: START + index * STEP,
    pool_id: POOL, candle_index: index, kind, phase: "entry", side: "long",
    price: 101, pnl_usd: null, position_id: "synthetic-position", intent_id: "synthetic-intent",
    detail: "", evidence: {}, ...overrides,
  };
}

function position(overrides: Partial<ReplayPosition> = {}): ReplayPosition {
  return {
    position_id: "synthetic-position", pool_id: POOL, side: "long", quantity: 1,
    entry_ts: START + STEP, entry_price: 101, mark_price: 102, mark_ts: START + STEP,
    stop_price: 91, target_price: 121, trailing_stop: null,
    entry_fees_usd: 0, entry_slippage_usd: 0, borrowed_usd: 0, borrowed_quantity: 0,
    stop_loss_price: 91, peak_high: 102, peak_low: 0, pending_exit: null, pending_exit_intent: null,
    financing_usd: 0, unrealised_pnl_usd: 1, ...overrides,
  };
}

function indicator(index: number, value: number | null, overrides: Partial<ReplayIndicatorValue> = {}): ReplayIndicatorValue {
  return {
    pool_id: POOL, key: "ema:77:15m", name: "ema", tf: "15m", component: "value",
    parameters: { period: 77 }, value, known_at_ts: START + (index + 1) * STEP, ...overrides,
  };
}

function replay(frames: readonly ReplayFrame[], events: readonly ReplayEvent[] = []): ReplayData {
  return {
    descriptor: {
      schema: "replay/v1", run_id: "synthetic-replay", status: "ready", reason: null,
      artifact_hash: "a".repeat(64), manifest_hash: "b".repeat(64), result_hash: "c".repeat(64),
      engine_version: "synthetic-test", recorder_version: "1.0.0", trace_origin: "recorded", data_origin: "synthetic",
      base_timeframe: "15m", initial_equity_usd: 10_000, frame_count: frames.length,
      event_count: events.length, pools: [{ pool_id: POOL }, { pool_id: OTHER }], chunks: [],
      code_commit: null, code_dirty: true, candle_hashes: {}, source_binding: null,
      indicators: [], trace_metadata: {},
      strategy: StrategySchema.parse(JSON.parse(MANIFEST.strategy)), risk_config: MANIFEST.risk_config,
      cost_model: MANIFEST.cost_model, final_metrics: {},
      effective_input: { window_start: START, window_end: null, candle_count: frames.length, pools: [] },
    },
    frames, events,
  };
}

function line(index: ReplayChartIndex, id: string): ReplayChartSeries {
  const found = index.seriesById.get(id);
  if (found === undefined) throw new Error(`Missing synthetic series ${id}`);
  return found;
}

describe("reached candle projection", () => {
  it("starts at one real candle rather than exposing an initial 60-bar window", () => {
    // #given a fully loaded immutable artifact
    const index = buildReplayChartIndex(replay(Array.from({ length: 80 }, (_, offset) => frame(offset))), POOL);
    // #when playback is reset to its first frame
    const shown = projectReplayCandles(index, 0);
    // #then only the first recorded candle is available
    expect(shown.map((bar) => bar.candle.ts)).toEqual([START]);
  });

  it("does not invent candles for frames where only another pool is active", () => {
    // #given a global frame between two local pool bars
    const middle = frame(1);
    const data = replay([frame(0), { ...middle, active_candles: middle.active_candles.map((bar) => ({ ...bar, pool_id: OTHER })) }, frame(2)]);
    // #when the gap frame is reached
    const index = buildReplayChartIndex(data, POOL);
    // #then there is still just the actual first candle
    expect([reachedReplayCandleCount(index, 1), projectReplayCandles(index, 2).map((bar) => bar.candle.ts)])
      .toEqual([1, [START, START + 2 * STEP]]);
  });

  it("keeps an inactive pool empty until its first actual bar", () => {
    // #given no candle for the selected pool in the reached prefix
    const index = buildReplayChartIndex(replay([frame(0), frame(1)]), OTHER);
    // #when projected
    const shown = projectReplayCandles(index, 1);
    // #then another pool's candle cannot stand in for it
    expect(shown).toEqual([]);
  });

  it("never admits an active candle whose timestamp is in a later frame", () => {
    // #given a temporally inconsistent candle, despite typed input
    const first = frame(0, { active_candles: frame(2).active_candles });
    // #when indexing its reached prefix
    const index = buildReplayChartIndex(replay([first]), POOL);
    // #then no future bar is drawable
    expect(projectReplayCandles(index, 0)).toEqual([]);
  });

  it("indexes sparse timestamps without snapping pre-window times or reading past the cursor", () => {
    // #given a series with a real gap
    const index = buildReplayChartIndex(replay([frame(0), frame(1, { active_candles: [] }), frame(2), frame(3)]), POOL);
    // #when locating pre-window, missing and future timestamps
    const results = [replayTimestampIndex(index, START - 1, 3), replayTimestampIndex(index, START + STEP, 3), replayTimestampIndex(index, START + 10 * STEP, 2)];
    // #then each lookup is bounded by the actual reached bars
    expect(results).toEqual([-1, 0, 1]);
  });

  it.each([
    [-10, 3, 0], [99, 3, 2], [1.9, 3, 1], [Number.NaN, 3, 0],
    [Number.POSITIVE_INFINITY, 3, 2], [Number.NEGATIVE_INFINITY, 3, 0], [0, 0, -1],
  ])("bounds cursor %s with %s frames to %s", (cursor, count, expected) => {
    // #given an arbitrary caller cursor
    // #when normalised to the available frames
    // #then no invalid offset survives
    expect(clampReplayChartCursor(cursor, count)).toBe(expected);
  });
});

describe("recorded event markers", () => {
  it("does not snap a future entry onto the newest reached candle", () => {
    // #given an eventual entry in a fully loaded event log
    const index = buildReplayChartIndex(replay([frame(0), frame(1), frame(2)], [event(0, 2, "entry", { price: 109 })]), POOL);
    // #when only frame one has been reached
    // #then no entry fact is exposed
    expect(projectReplayMarkers(index, 1)).toEqual([]);
  });

  it("does not show an event before its explicitly recorded known-at time", () => {
    // #given an event placed in an earlier frame than its evidence allows
    const index = buildReplayChartIndex(replay([frame(0)], [event(0, 0, "entry", { evidence: { known_at_ts: START + 2 * STEP } })]), POOL);
    // #when only that earlier frame is reached
    // #then neither its marker nor its position levels are published
    expect({ markers: projectReplayMarkers(index, 0), levels: index.series }).toEqual({ markers: [], levels: [] });
  });

  it.each(["stopLoss", "takeProfit", "trailingStop"])("keeps same-bar entry and %s exit at their recorded prices in sequence order", (reason) => {
    // #given both fills in a single candle and a later unrelated fill
    const events = [event(0, 1, "entry", { price: 101.1 }), event(1, 1, "exit", { detail: reason, price: 97.3, pnl_usd: -4.1 }), event(2, 2, "entry", { price: 500 })];
    const index = buildReplayChartIndex(replay([frame(0), frame(1), frame(2)], events), POOL);
    // #when the ambiguous candle is reached
    const markers = projectReplayMarkers(index, 1);
    // #then no OHLC or stop policy is used to guess either fill
    expect(markers.map((marker) => ({ seq: marker.seq, price: marker.price, time: marker.time, kind: marker.kind }))).toEqual([
      { seq: 0, price: 101.1, time: START + STEP, kind: "entry" },
      { seq: 1, price: 97.3, time: START + STEP, kind: "exit" },
    ]);
  });

  it("distinguishes long and short entries by shape and actual price anchoring", () => {
    // #given long and short fills in successive candles
    const index = buildReplayChartIndex(replay([frame(0), frame(1)], [event(0, 0, "entry"), event(1, 1, "entry", { side: "short", price: 103.7 })]), POOL);
    // #when both are reached
    const markers = projectReplayMarkers(index, 1);
    // #then direction is not conveyed by colour alone
    expect(markers.map(({ shape, position, text }) => ({ shape, position, text }))).toEqual([
      { shape: "arrowUp", position: "atPriceBottom", text: "Long entry $101.00" },
      { shape: "arrowDown", position: "atPriceTop", text: "Short entry $103.70" },
    ]);
  });

  it("uses the current exit reason and actual PnL rather than a future trade document", () => {
    // #given a reached exit with the recorder's reason in detail
    const index = buildReplayChartIndex(replay([frame(0)], [event(0, 0, "exit", { detail: "takeProfit", price: 108, pnl_usd: 6.25, evidence: { trade: { exit_reason: "liquidation", pnl_usd: -999 } } })]), POOL);
    // #when rendered as a marker
    // #then only the reached event's own facts are named
    expect(projectReplayMarkers(index, 0)[0]?.text).toBe("Take profit $108.00 · PnL +$6.25");
  });

  it("gives liquidation its own shape, count and reached realised PnL", () => {
    // #given a liquidation fill
    const index = buildReplayChartIndex(replay([frame(0)], [event(0, 0, "liquidation", { price: 89.1, pnl_usd: -12.7 })]), POOL);
    // #when reached
    const marker = projectReplayMarkers(index, 0)[0];
    // #then it is distinct from an ordinary losing exit
    expect({ kind: marker?.kind, shape: marker?.shape, tone: marker?.tone, count: reachedReplayMarkerCounts(index, 0).liquidation, text: marker?.text })
      .toEqual({ kind: "liquidation", shape: "square", tone: "liq", count: 1, text: "Liquidation $89.1000 · PnL −$12.70" });
  });

  it("shows a refusal without inventing a fill price", () => {
    // #given the recorder's unpriced rejected entry
    const index = buildReplayChartIndex(replay([frame(0)], [event(0, 0, "riskRejected", { price: null })]), POOL);
    // #when reached
    const marker = projectReplayMarkers(index, 0)[0];
    // #then the marker explicitly says no fill and has no fabricated Y price
    expect({ kind: marker?.kind, price: marker?.price, position: marker?.position, text: marker?.text })
      .toEqual({ kind: "refusal", price: null, position: "aboveBar", text: "Long refused (no fill)" });
  });

  it("never promotes a refused proposal's reference price to an execution marker", () => {
    // #given a refused proposal carrying a recorded reference price
    const index = buildReplayChartIndex(replay([frame(0)], [event(0, 0, "riskRejected", { price: 101 })]), POOL);
    // #when markers are projected
    // #then the refusal remains unpriced and explicitly unfilled
    expect(projectReplayMarkers(index, 0).map(({ price, position, text }) => ({ price, position, text })))
      .toEqual([{ price: null, position: "aboveBar", text: "Long refused (no fill)" }]);
  });

  it("never marks signals, pending intents or successful risk checks as executed fills", () => {
    // #given non-fill observations that happen to carry a price
    const events = ["signal", "pending", "riskCheck", "stopUpdated", "financing"].map((kind, seq) => event(seq, 0, kind));
    // #when all are reached
    const index = buildReplayChartIndex(replay([frame(0)], events), POOL);
    // #then an explicitly pending observation never becomes an executed fill
    expect(projectReplayMarkers(index, 0).map(({ kind, price, text }) => ({ kind, price, text })))
      .toEqual([{ kind: "pending", price: null, text: "Pending (not a fill)" }]);
  });

  it("does not move bad execution coordinates backwards or share another pool's markers", () => {
    // #given future, older-bar, nonexistent and other-pool execution coordinates
    const events = [event(0, 0, "entry", { candle_index: 2 }), event(1, 1, "entry", { candle_index: 0 }), event(2, 1, "exit", { candle_index: 99 }), event(3, 1, "entry", { pool_id: OTHER })];
    // #when the selected pool is projected
    const index = buildReplayChartIndex(replay([frame(0), frame(1), frame(2)], events), POOL);
    // #then missing coordinates do not become plausible-looking executions
    expect(projectReplayMarkers(index, 2)).toEqual([]);
  });

  it("provides cumulative DOM-safe counts without future events", () => {
    // #given one event of each type on different frames
    const events = [event(0, 0, "entry"), event(1, 1, "exit"), event(2, 2, "liquidation"), event(3, 3, "riskRejected", { price: null })];
    const index = buildReplayChartIndex(replay([frame(0), frame(1), frame(2), frame(3)], events), POOL);
    // #when frame one is reached
    // #then counts cannot reveal a later liquidation or refusal
    expect(reachedReplayMarkerCounts(index, 1)).toEqual({ total: 2, entry: 1, exit: 1, liquidation: 0, refusal: 0, signal: 0, pending: 0 });
  });
});

describe("recorded indicator projection", () => {
  it("connects consecutive recorded values into one exact line segment", () => {
    // #given consecutive samples that deliberately differ from any recomputed EMA
    const frames = [frame(0, { indicator_values: [indicator(0, 321.123)] }), frame(1, { indicator_values: [indicator(1, 319.5)] }), frame(2, { indicator_values: [indicator(2, 325.75)] })];
    const series = line(buildReplayChartIndex(replay(frames), POOL), "indicator:ema:77:15m");
    // #when reached observations are converted to native chart segments
    const segments = projectReplaySeriesSegments(series, 2, STEP);
    // #then the renderer receives one connected run of the exact source values
    expect(segments).toEqual([[{ time: START, value: 321.123 }, { time: START + STEP, value: 319.5 }, { time: START + 2 * STEP, value: 325.75 }]]);
  });

  it("starts new connected segments after explicit nulls and omitted observations", () => {
    // #given two unavailable observations between valid recorded runs
    const values = [10, 11, null, 13, undefined, 15, 16];
    const frames = values.map((value, offset) => frame(offset, { indicator_values: value === undefined ? [] : [indicator(offset, value)] }));
    const series = line(buildReplayChartIndex(replay(frames), POOL), "indicator:ema:77:15m");
    // #when the full reached prefix is projected
    const segments = projectReplaySeriesSegments(series, 6, STEP);
    // #then no native line can join the values on opposite sides of either gap
    expect(segments).toEqual([
      [{ time: START, value: 10 }, { time: START + STEP, value: 11 }],
      [{ time: START + 3 * STEP, value: 13 }],
      [{ time: START + 5 * STEP, value: 15 }, { time: START + 6 * STEP, value: 16 }],
    ]);
  });

  it("splits a missing candle interval even when its surrounding global frames are consecutive", () => {
    // #given no global frame at a missing candle's timestamp
    const later = frame(2, { frame_index: 1, indicator_values: [indicator(2, 20)] });
    const series = line(buildReplayChartIndex(replay([frame(0, { indicator_values: [indicator(0, 10)] }), later]), POOL), "indicator:ema:77:15m");
    // #when the source base interval is applied to the recorded observations
    const segments = projectReplaySeriesSegments(series, 1, STEP);
    // #then compressed frame numbering cannot draw across the real time gap
    expect(segments).toEqual([[{ time: START, value: 10 }], [{ time: START + 2 * STEP, value: 20 }]]);
  });

  it("bounds connected segments to the reached cursor through rewind and reset", () => {
    // #given an eventual connected run after a null observation
    const frames = [10, null, 20, 21].map((value, offset) => frame(offset, { indicator_values: [indicator(offset, value)] }));
    const series = line(buildReplayChartIndex(replay(frames), POOL), "indicator:ema:77:15m");
    // #when seeking to the end, rewinding and resetting
    projectReplaySeriesSegments(series, 3, STEP);
    const prefixes = [projectReplaySeriesSegments(series, 2, STEP), projectReplaySeriesSegments(series, 0, STEP)];
    // #then no later point or segment survives the rewind
    expect(prefixes).toEqual([[[{ time: START, value: 10 }], [{ time: START + 2 * STEP, value: 20 }]], [[{ time: START, value: 10 }]]]);
  });

  it("does not publish any connected segment when every reached observation is null", () => {
    // #given warm-up nulls before an eventual valid indicator value
    const frames = [null, null, 20].map((value, offset) => frame(offset, { indicator_values: [indicator(offset, value)] }));
    const series = line(buildReplayChartIndex(replay(frames), POOL), "indicator:ema:77:15m");
    // #when only the warm-up prefix is reached
    // #then there is no zero or future endpoint to render
    expect(projectReplaySeriesSegments(series, 1, STEP)).toEqual([]);
  });

  it("keeps actual parameters and recorded values without recomputing an EMA", () => {
    // #given an intentionally unusual recorded sample
    const index = buildReplayChartIndex(replay([frame(0, { indicator_values: [indicator(0, 321.123)] })]), POOL);
    const series = line(index, "indicator:ema:77:15m");
    // #when projected, even though one candle cannot warm up a 77-period EMA
    // #then the observation, not new indicator maths, is the source
    expect({ label: series.label, points: projectReplaySeries(series, 0) }).toEqual({ label: "Exponential moving average (period=77) · 15m · value", points: [{ time: START, value: 321.123 }] });
  });

  it("preserves explicit nulls and omitted samples as whitespace, not last-known values", () => {
    // #given valid, null, missing and valid observations
    const frames = [frame(0, { indicator_values: [indicator(0, 10)] }), frame(1, { indicator_values: [indicator(1, null)] }), frame(2), frame(3, { indicator_values: [indicator(3, 14)] })];
    const index = buildReplayChartIndex(replay(frames), POOL);
    const series = line(index, "indicator:ema:77:15m");
    // #when the four-frame prefix is projected
    // #then the gap is neither zero padded nor carried
    expect(projectReplaySeries(series, 3)).toEqual([{ time: START, value: 10 }, { time: START + STEP }, { time: START + 2 * STEP }, { time: START + 3 * STEP, value: 14 }]);
  });

  it("does not read a completed coarse sample before its known-at close", () => {
    // #given a sample with a source close later than the reached frame
    const sample = indicator(0, 999, { tf: "1h", known_at_ts: START + 4 * STEP });
    const index = buildReplayChartIndex(replay([frame(0, { indicator_values: [sample] })]), POOL);
    // #when projected before that source was known
    // #then it remains whitespace
    expect(projectReplaySeries(line(index, "indicator:ema:77:15m"), 0)).toEqual([{ time: START }]);
  });

  it("does not carry values into tooltips at a null, missing or unreached time", () => {
    // #given a valid sample followed by a null sample
    const index = buildReplayChartIndex(replay([frame(0, { indicator_values: [indicator(0, 10)] }), frame(1, { indicator_values: [indicator(1, null)] }), frame(2, { indicator_values: [indicator(2, 20)] })]), POOL);
    const series = line(index, "indicator:ema:77:15m");
    // #when a legend asks for exact times
    // #then it receives null, not an earlier or eventual numeric value
    expect([replaySampleAt(series, START + STEP, 1)?.value, replaySampleAt(series, START + 1, 1), replaySampleAt(series, START + 2 * STEP, 1)])
      .toEqual([null, null, null]);
  });

  it("keeps distinct configured requests separate and oscillator components in their own pane group", () => {
    // #given two EMAs and two recorded MACD components
    const samples = [indicator(0, 1), indicator(0, 2, { key: "ema:11", parameters: { period: 11 } }), indicator(0, 3, { key: "macd:line", name: "macd", component: "line", parameters: { fast: 5, slow: 17, signal: 6 } }), indicator(0, 4, { key: "macd:signal", name: "macd", component: "signal", parameters: { fast: 5, slow: 17, signal: 6 } })];
    // #when metadata is indexed
    const index = buildReplayChartIndex(replay([frame(0, { indicator_values: samples })]), POOL);
    // #then each request has its own series and MACD components share one non-price pane
    expect(index.indicators.map(({ pane, paneKey }) => ({ pane, paneKey }))).toEqual([
      { pane: "price", paneKey: "ema:15m:period=77" }, { pane: "price", paneKey: "ema:15m:period=11" },
      { pane: "oscillator", paneKey: "macd:15m:fast=5, signal=6, slow=17" }, { pane: "oscillator", paneKey: "macd:15m:fast=5, signal=6, slow=17" },
    ]);
  });

  it("excludes another pool's samples and future samples even when the complete data is loaded", () => {
    // #given one other-pool sample now and one selected-pool sample later
    const index = buildReplayChartIndex(replay([frame(0, { indicator_values: [indicator(0, 50, { pool_id: OTHER })] }), frame(1, { indicator_values: [indicator(1, 90)] })]), POOL);
    // #when at frame zero
    // #then no selected-pool indicator value exists
    expect(index.indicators.map((series) => projectReplaySeries(series, 0))).toEqual([[]]);
  });
});

describe("bounded recorded position levels", () => {
  it("ends every drawable stop segment at a reached observation and breaks across a missing candle", () => {
    // #given the same recorded stop around a missing pool candle and a later flat frame
    const frames = [frame(0), frame(1, { positions: [position()] }), frame(2, { active_candles: [] }), frame(3, { positions: [position({ mark_ts: START + 3 * STEP })] }), frame(4)];
    const series = line(buildReplayChartIndex(replay(frames), POOL), "position:synthetic-position:stop");
    // #when the cursor passes both the gap and the final flat candle
    const segments = projectReplaySeriesSegments(series, 4, STEP);
    // #then neither the gap nor any future candle is covered by the stop line
    expect(segments).toEqual([[{ time: START + STEP, value: 91 }], [{ time: START + 3 * STEP, value: 91 }]]);
  });

  it("starts at entry, preserves null targets and plots each recorded trailing change only when reached", () => {
    // #given a position that exists on two frames and is absent before and after
    const index = buildReplayChartIndex(replay([frame(0), frame(1, { positions: [position()] }), frame(2, { positions: [position({ mark_ts: START + 2 * STEP, trailing_stop: 98.2, target_price: null })] }), frame(3)]), POOL);
    // #when the cursor is at the entry and then the later frame
    const trailing = line(index, "position:synthetic-position:trailing");
    const target = line(index, "position:synthetic-position:target");
    // #then no segment reaches before entry, past a close or into a future target
    expect({ before: projectReplaySeries(trailing, 0), entry: projectReplaySeries(trailing, 1), later: projectReplaySeries(trailing, 3), target: projectReplaySeries(target, 2) }).toEqual({
      before: [], entry: [{ time: START + STEP }], later: [{ time: START + STEP }, { time: START + 2 * STEP, value: 98.2 }], target: [{ time: START + STEP, value: 121 }, { time: START + 2 * STEP }],
    });
  });

  it("records same-bar stop and target levels from stopUpdated even when the end snapshot is flat", () => {
    // #given an entry, its initial levels and a stop exit all in one candle
    const events = [event(0, 1, "entry"), event(1, 1, "stopUpdated", { price: null, evidence: { stop_loss_price: 91.2, target_price: 124.5, trailing_stop: null } }), event(2, 1, "exit", { detail: "stopLoss", price: 90.9, pnl_usd: -10.1, evidence: { stop_loss_price: 91.2, target_price: 124.5, trailing_stop: null, trade: { exit_price: 90.9 } } })];
    const index = buildReplayChartIndex(replay([frame(0), frame(1), frame(2)], events), POOL);
    // #when that candle completes with no open position
    // #then the planned levels are still recorded and are not replaced by the exit fill
    expect(["entry", "stop", "target", "trailing"].map((name) => projectReplaySeries(line(index, `position:synthetic-position:${name}`), 2))).toEqual([
      [{ time: START + STEP, value: 101 }], [{ time: START + STEP, value: 91.2 }], [{ time: START + STEP, value: 124.5 }], [{ time: START + STEP }],
    ]);
  });

  it("uses a recorded trailing after value and never computes a candidate from OHLC", () => {
    // #given an entry and a later actual trailing update without an open end snapshot
    const events = [event(0, 0, "entry"), event(1, 1, "stopUpdated", { phase: "trailing", price: null, evidence: { after: 94.125, candidate: 95, peak_high: 10_000, known_at_ts: START + 2 * STEP } })];
    const index = buildReplayChartIndex(replay([frame(0), frame(1)]), POOL);
    const withEvents = buildReplayChartIndex(replay([frame(0), frame(1)], events), POOL);
    // #when projected
    // #then the observed after value wins, and candles alone create no levels
    expect({ withoutEvents: index.series.length, trailing: projectReplaySeries(line(withEvents, "position:synthetic-position:trailing"), 1) }).toEqual({ withoutEvents: 0, trailing: [{ time: START }, { time: START + STEP, value: 94.125 }] });
  });

  it("does not borrow future trade PnL, target or stop facts at entry", () => {
    // #given hostile hindsight fields nested in a reached entry's trade evidence
    const index = buildReplayChartIndex(replay([frame(0)], [event(0, 0, "entry", { evidence: { trade: { pnl_usd: 123_456, stop_price: 88, target_price: 999, exit_price: 999 } } })]), POOL);
    // #when projecting levels and marker text
    // #then only the entry event's own fill appears
    expect({ stop: projectReplaySeries(line(index, "position:synthetic-position:stop"), 0), target: projectReplaySeries(line(index, "position:synthetic-position:target"), 0), marker: projectReplayMarkers(index, 0)[0]?.text })
      .toEqual({ stop: [{ time: START }], target: [{ time: START }], marker: "Long entry $101.00" });
  });

  it("keeps short level geometry as recorded, without applying long-side formulae", () => {
    // #given a synthetic short with stop above entry and target below
    const index = buildReplayChartIndex(replay([frame(0), frame(1, { positions: [position({ side: "short", stop_price: 108, stop_loss_price: 112, target_price: 84, trailing_stop: 108 })] })]), POOL);
    // #when all three levels are projected
    // #then the record is copied unchanged
    expect(["stop", "target", "trailing"].map((name) => projectReplaySeries(line(index, `position:synthetic-position:${name}`), 1))).toEqual([
      [{ time: START + STEP, value: 112 }], [{ time: START + STEP, value: 84 }], [{ time: START + STEP, value: 108 }],
    ]);
  });
});

describe("rewind, long histories and presentation boundaries", () => {
  it("restores every series and marker projection exactly after forward, rewind and reset", () => {
    // #given a fully loaded artifact with later positions, samples and fills
    const data = replay([frame(0, { indicator_values: [indicator(0, null)] }), frame(1, { positions: [position()], indicator_values: [indicator(1, 105)] }), frame(2, { indicator_values: [indicator(2, 106)] })], [event(0, 1, "entry"), event(1, 2, "exit", { pnl_usd: 4 })]);
    const before = JSON.stringify(data);
    const index = buildReplayChartIndex(data, POOL);
    const project = (cursor: number) => ({ candles: projectReplayCandles(index, cursor), markers: projectReplayMarkers(index, cursor), lines: index.series.map((series) => projectReplaySeries(series, cursor)) });
    const first = project(0);
    // #when repeatedly seeking in both directions
    project(2); project(0); project(1); project(2);
    // #then reset is identical to first load and source snapshots are unmodified
    expect({ reset: project(0), source: JSON.stringify(data) }).toEqual({ reset: first, source: before });
  });

  it("clears all projections for an empty artifact", () => {
    // #given no loaded frames or observations
    const index = buildReplayChartIndex(replay([]), POOL);
    // #when seeking or resetting
    // #then candles, levels and marker counts are all empty
    expect({ candles: projectReplayCandles(index, 50), markers: projectReplayMarkers(index, 50), series: index.series, counts: reachedReplayMarkerCounts(index, 50) }).toEqual({ candles: [], markers: [], series: [], counts: { total: 0, entry: 0, exit: 0, liquidation: 0, refusal: 0, signal: 0, pending: 0 } });
  });

  it("indexes a long history once and bounds timestamp and sample searches to the reached prefix", () => {
    // #given ten thousand synthetic frames and one recorded sample per candle
    const frames = Array.from({ length: 10_000 }, (_, offset) => frame(offset, { indicator_values: [indicator(offset, offset % 17 === 0 ? null : offset)] }));
    const index = buildReplayChartIndex(replay(frames), POOL);
    const series = line(index, "indicator:ema:77:15m");
    const bounded = { ...index, candles: new Proxy(index.candles, { get(target, property, receiver) {
      if (typeof property === "string" && /^\d+$/.test(property) && Number(property) > 9) throw new Error("Read a future candle");
      return Reflect.get(target, property, receiver);
    } }) };
    // #when locating a future timestamp at frame nine
    const offset = replayTimestampIndex(bounded, START + 9_999 * STEP, 9);
    // #then lookups and per-frame update indexes do not traverse the full history
    expect({ offset, candles: reachedReplayCandleCount(index, 9), samples: reachedReplaySampleCount(series, 9), dirty: index.seriesUpdates[9], end: replaySampleAt(series, START + 9 * STEP, 9)?.value }).toEqual({ offset: 9, candles: 10, samples: 10, dirty: [series.id], end: 9 });
  });

  it.each([[1, 60, { from: -0.5, to: 0.5 }], [10_000, 60, { from: 9_939.5, to: 9_999.5 }], [0, 60, null]])("bounds following for %s reached candles", (count, bars, expected) => {
    // #given an initial viewing preference and the reached count
    // #when following the cursor
    // #then no full-run fit or future candle count is used
    expect(replayFollowRange(count, bars)).toEqual(expected);
  });

  it("strips misleading controls and bounds labels without interpreting HTML", () => {
    // #given attacker-controlled pool or indicator text
    const label = "<img src=x>\u0000\u202e" + "x".repeat(200);
    // #when formatting for a React text node
    // #then controls and excessive content cannot change presentation direction
    expect(replayChartLabel(label, 16)).toBe("<img src=x>xxxxx");
  });
});

describe("chart display preferences and selection", () => {
  it("keeps the displayed timeframe bound to supported recorded intervals", () => {
    // #given the stored base interval rather than an interactive timeframe fiction
    // #when looking up its display cadence
    // #then only the actual supported source intervals resolve
    expect([replayTimeframeSeconds("15m"), replayTimeframeSeconds("1h"), replayTimeframeSeconds("2h")]).toEqual([900, 3_600, undefined]);
  });

  it("keeps indicator colour identity stable when another series is hidden", () => {
    // #given recorded indicator identities in two presentation orders
    const ids = ["indicator:ema:20:15m", "indicator:ema:50:15m", "indicator:rsi:14:15m"];
    // #when the first line is hidden and the remaining lines are reordered
    const palette = replayIndicatorPalette(ids);
    const full = Object.fromEntries(palette);
    const changed = Object.fromEntries(ids.slice(1).reverse().map((id) => [id, palette.get(id)]));
    // #then no surviving line changes colour with its list position
    expect(changed).toEqual({ "indicator:rsi:14:15m": full["indicator:rsi:14:15m"], "indicator:ema:50:15m": full["indicator:ema:50:15m"] });
  });

  it("uses distinct palette entries for the reference's two recorded EMA identities", () => {
    // #given independently configured EMAs
    // #when their stable palette identity is resolved
    // #then their lines are not rendered as the same lime overlay
    expect([...replayIndicatorPalette(["indicator:ema:50:15m", "indicator:ema:20:15m"]).entries()]).toEqual([["indicator:ema:20:15m", 0], ["indicator:ema:50:15m", 1]]);
  });

  it("keeps palette assignments independent of source ordering and duplicate keys", () => {
    // #given the same immutable indicator set in different source orders
    const first = replayIndicatorPalette(["indicator:rsi", "indicator:ema:20", "indicator:ema:50"]);
    // #when source components repeat a key or arrive in a different order
    const second = replayIndicatorPalette(["indicator:ema:50", "indicator:ema:20", "indicator:ema:20", "indicator:rsi"]);
    // #then each distinct configured indicator retains its colour index
    expect([...second]).toEqual([...first]);
  });

  it("shortens the visible legend without discarding timeframe or component identity", () => {
    // #given full provenance labels retained in each legend tooltip
    // #when producing compact inline labels
    // #then the period, source interval and non-default component remain legible
    expect([replayIndicatorShortLabel("Exponential moving average (period=20) · 15m · value"), replayIndicatorShortLabel("Bollinger bands (period=20) · 1h · upper")])
      .toEqual(["EMA 20 · 15m", "Bollinger bands 20 · 1h · upper"]);
  });

  it.each(["candlestick", "line", "area"] as const)("projects only reached prices in %s mode", (mode) => {
    // #given a sparse pool followed by a future candle
    const index = buildReplayChartIndex(replay([frame(0), frame(1, { active_candles: [] }), frame(2), frame(3)]), POOL);
    // #when changing the visual mode at frame two
    const points = projectReplayCandles(index, 2).map((bar) => replayPricePoint(bar, mode));
    // #then modes do not insert candles or expose the future
    expect(points).toEqual(mode === "candlestick"
      ? [{ time: START, open: 100, high: 110, low: 90, close: 102 }, { time: START + 2 * STEP, open: 100, high: 110, low: 90, close: 102 }]
      : [{ time: START, value: 102 }, { time: START + 2 * STEP, value: 102 }]);
  });

  it("keeps Auto density independent of eventual history length", () => {
    // #given a container that has room for 80 normal-width candles
    // #when its reached count differs
    const bars = [replayVisibleBars(720, "auto", 1), replayVisibleBars(720, "auto", 10_000)];
    // #then density does not reveal or fit to future candles
    expect(bars).toEqual([80, 80]);
  });

  it.each([
    [0, "auto", 1, 60], [390, "auto", 1, 43], [9, "auto", 1, 1],
    [720, "30", 1, 30], [720, "all", 1, 1], [720, "all", 80, 80],
  ] as const)("resolves width %s and window %s at %s reached candles", (width, window, count, expected) => {
    // #given display-only density or a visible history window
    // #when the view resolves its capacity
    // #then it uses only the container and reached history
    expect(replayVisibleBars(width, window, count)).toBe(expected);
  });

  it("keeps the first-candle view bounded even with a wide Auto capacity", () => {
    // #given one reached candle and a wide chart
    const bars = replayVisibleBars(1_440, "auto", 1);
    // #when following at reset
    // #then the viewport has no future-candle room
    expect(replayFollowRange(1, bars)).toEqual({ from: -0.5, to: 0.5 });
  });

  it("focuses an old event region inside reached history without snapping a future selection back", () => {
    // #given a fully loaded index with an old and an eventual fill
    const index = buildReplayChartIndex(replay(Array.from({ length: 100 }, (_, offset) => frame(offset))), POOL);
    // #when focusing an old candle, a future candle or an empty history
    // #then every non-null range is contained in the reached prefix
    expect([replayFocusRange(60, 8, 30), replayFocusRange(60, 59, 30), replayFocusRange(60, 60, 30), replayFocusRange(0, 0, 30), reachedReplayCandleCount(index, 59)])
      .toEqual([{ from: -0.5, to: 29.5 }, { from: 29.5, to: 59.5 }, null, null, 60]);
  });

  it("locates only reached selected events, including non-fill evidence, on actual pool candles", () => {
    // #given a non-fill observation now, an eventual fill and bad coordinates
    const events = [event(0, 0, "signal", { evidence: { status: "false" } }), event(1, 2, "entry"), event(2, 1, "entry", { candle_index: 0 })];
    const index = buildReplayChartIndex(replay([frame(0), frame(1), frame(2)], events), POOL);
    // #when selecting at frame one
    // #then a selected observation can focus its region without inventing a marker or future seek
    expect([replaySelectedEvent(index, 1, "event:0"), replaySelectedEvent(index, 1, "event:1"), replaySelectedEvent(index, 1, "event:2"), replaySelectedEvent(index, 1, "missing")])
      .toEqual([{ candleIndex: 0, frameIndex: 0, positionId: "synthetic-position" }, null, null, null]);
  });

  it("labels only the selected marker while category and position filters remain reversible", () => {
    // #given two reached entries for different positions plus a future entry
    const events = [event(0, 0, "entry"), event(1, 1, "entry", { position_id: "other-position" }), event(2, 2, "entry")];
    const index = buildReplayChartIndex(replay([frame(0), frame(1), frame(2)], events), POOL);
    // #when hidden entry markers are overridden by a selected reached event
    const selected = projectReplayMarkers(index, 1, { hidden: new Set(["entry"]), selectedEventId: "event:1", selectedPositionId: "synthetic-position", compact: true });
    const compact = projectReplayMarkers(index, 1, { compact: true });
    // #then selection makes one fact legible, never every label or an eventual marker
    expect({ selected: selected.map(({ id, text }) => ({ id, text })), compact: compact.map(({ id, text }) => ({ id, text })), filtered: projectReplayMarkers(index, 1, { selectedPositionId: "synthetic-position" }).map(({ id }) => id) })
      .toEqual({ selected: [{ id: "event:1", text: "Long entry $101.00" }], compact: [{ id: "event:0", text: "" }, { id: "event:1", text: "" }], filtered: ["event:0"] });
  });

  it("uses only recorded true signals and pending observations without converting their prices to fills", () => {
    // #given recorder outcomes plus a pending event that happens to carry a price
    const events = [event(0, 0, "signal", { evidence: { status: "true", rule: "entry" } }), event(1, 0, "signal", { evidence: { status: "false" } }), event(2, 0, "signal", { evidence: { status: "undefined" } }), event(3, 0, "pending", { evidence: { action: "entry" } })];
    const index = buildReplayChartIndex(replay([frame(0)]), POOL);
    const recorded = buildReplayChartIndex(replay([frame(0)], events), POOL);
    // #when observations are enabled on the chart
    // #then candles alone infer nothing and observed proposals never gain a fill price
    expect({ absent: projectReplayMarkers(index, 0), recorded: projectReplayMarkers(recorded, 0).map(({ kind, price, position, text }) => ({ kind, price, position, text })) })
      .toEqual({ absent: [], recorded: [
        { kind: "signal", price: null, position: "aboveBar", text: "Signal true · entry (not a fill)" },
        { kind: "pending", price: null, position: "aboveBar", text: "Pending · entry (not a fill)" },
      ] });
  });

  it("exposes axis levels only at their recorded time and for the selected position", () => {
    // #given two actual positions and a later flat candle
    const first = position();
    const second = position({ position_id: "other-position", entry_price: 103, stop_price: 95, target_price: 125 });
    const index = buildReplayChartIndex(replay([frame(0), frame(1, { positions: [first, second] }), frame(2)]), POOL);
    // #when levels are inspected before entry, at entry and after the close
    // #then no axis label carries into unrelated candles or other positions
    expect([replayLevelsAt(index, START, 2).length, replayLevelsAt(index, START + STEP, 1, "other-position").map(({ id }) => id), replayLevelsAt(index, START + 2 * STEP, 2).length])
      .toEqual([0, ["position:other-position:entry", "position:other-position:stop", "position:other-position:target"], 0]);
  });

  it("does not resurrect a closed position's stop from a later signal event", () => {
    // #given a completed position followed by a later observation sharing the recorder's position id
    const events = [event(0, 0, "entry"), event(1, 0, "stopUpdated", { evidence: { stop_loss_price: 91 } }), event(2, 0, "exit"), event(3, 1, "signal", { evidence: { status: "true" } })];
    const index = buildReplayChartIndex(replay([frame(0), frame(1)], events), POOL);
    // #when the later close is inspected
    // #then historical level metadata cannot make the old stop relevant again
    expect(replayLevelsAt(index, START + STEP, 1)).toEqual([]);
  });

  it("keeps the initial stop loss separate from a subsequently tightened effective trailing stop", () => {
    // #given a contemporaneous end snapshot with a tightened trailing stop
    const frames = [frame(0), frame(1, { positions: [position()] }), frame(2, { positions: [position({ stop_price: 99, stop_loss_price: 91, trailing_stop: 99 })] })];
    const index = buildReplayChartIndex(replay(frames), POOL);
    // #when projecting the stop and trailing samples before and after that update
    // #then the final effective stop cannot overwrite the initial stop or earlier trailing samples
    expect({ stop: projectReplaySeries(line(index, "position:synthetic-position:stop"), 2), trailing: projectReplaySeries(line(index, "position:synthetic-position:trailing"), 2) })
      .toEqual({ stop: [{ time: START + STEP, value: 91 }, { time: START + 2 * STEP, value: 91 }], trailing: [{ time: START + STEP }, { time: START + 2 * STEP, value: 99 }] });
  });
});

describe("visual-only study isolation", () => {
  it.each(["ema", "sma", "rsi"] as const)("keeps %s visual samples causal, separate and prefix-bound", (kind) => {
    // #given recorded evidence that deliberately disagrees with any chart calculation
    const frames = Array.from({ length: 8 }, (_, offset) => frame(offset, { indicator_values: [indicator(offset, 999)] }));
    const index = buildReplayChartIndex(replay(frames), POOL);
    const truncated = buildReplayChartIndex(replay(frames.slice(0, 5)), POOL);
    // #when a visual-only base-timeframe study is added to each prefix
    const full = buildReplayVisualStudy(index, "15m", { kind, period: 2 });
    const prefix = buildReplayVisualStudy(truncated, "15m", { kind, period: 2 });
    // #then future inputs cannot affect reached values or replace recorded evidence
    expect({ prefix: full === null ? null : projectReplaySeries(full, 4), recorded: replaySampleAt(line(index, "indicator:ema:77:15m"), START + 4 * STEP, 4)?.value, label: full?.label.includes("Visual only") })
      .toEqual({ prefix: prefix === null ? null : projectReplaySeries(prefix, 4), recorded: 999, label: true });
  });

  it("preserves null warm-up and restarts it after a gap instead of creating candles", () => {
    // #given two contiguous candles, a missing interval and two more candles
    const index = buildReplayChartIndex(replay([frame(0), frame(1), frame(2, { active_candles: [] }), frame(3), frame(4)]), POOL);
    // #when calculating a visual-only two-period average
    const visual = buildReplayVisualStudy(index, "15m", { kind: "sma", period: 2 });
    // #then missing time is absent and each segment warms up with null, never zero
    expect(visual === null ? null : projectReplaySeries(visual, 4)).toEqual([
      { time: START }, { time: START + STEP, value: 102 }, { time: START + 3 * STEP }, { time: START + 4 * STEP, value: 102 },
    ]);
  });

  it.each([["2h", 20], ["15m", 0], ["15m", 1.5], ["15m", 501]] as const)("refuses unsupported visual timeframe %s or period %s", (timeframe, period) => {
    // #given only recorded base-timeframe candles
    const index = buildReplayChartIndex(replay([frame(0)]), POOL);
    // #when an unsupported timeframe or invalid parameter is requested
    // #then the chart refuses instead of synthesising a source
    expect(buildReplayVisualStudy(index, timeframe, { kind: "ema", period })).toBeNull();
  });
});
