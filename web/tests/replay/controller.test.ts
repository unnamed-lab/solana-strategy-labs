import { createElement } from "react";
import { renderToString } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { ReplayControls } from "@/components/replay/replay-controls";
import type { ReplayControlsProps } from "@/components/replay/replay-controls";
import runFixture from "@/fixtures/run-synthetic.json";
import { RunDetailResponseSchema, StrategySchema } from "@/lib/contract";
import type { ReplayAccount, ReplayData, ReplayEvent, ReplayFrame } from "@/lib/contract/replay";
import {
  REPLAY_SPEEDS,
  advanceReplay,
  createReplayState,
  replayProgress,
  replayReducer,
  seekReplay,
  stepReplay,
} from "@/lib/replay/controller";
import type { ReplayAction, ReplayState } from "@/lib/replay/controller";
import {
  adjacentReplayEvent,
  createReplayIndex,
  eventsAt,
  frameAt,
  selectedEventAt,
  visibleEventCount,
  visibleEvents,
} from "@/lib/replay/state";
import {
  createReplayController,
  createReplayScheduler,
  useReplay,
} from "@/lib/replay/use-replay";
import type { ReplayClockHost } from "@/lib/replay/use-replay";

const source = RunDetailResponseSchema.parse(runFixture);
const START = 1_788_220_800;
const SYNTHETIC_ACCOUNT: ReplayAccount = {
  cash_usd: 1_000,
  position_usd: 0,
  equity_usd: 1_000,
  realised_pnl_usd: 0,
  unrealised_pnl_usd: 0,
  return_fraction: 0,
  drawdown_fraction: 0,
  max_drawdown_fraction: 0,
  fees_usd: 0,
  slippage_usd: 0,
  financing_usd: 0,
  completed_trades: 0,
  wins: 0,
  losses: 0,
  liquidations: 0,
  risk_state: "ACTIVE",
};

interface EventDefinition {
  frame: number;
  kind: string;
  id: string;
  evidence?: ReplayEvent["evidence"];
}

const SYNTHETIC_EVENTS: readonly EventDefinition[] = [
  { frame: 0, kind: "signal", id: "warmup", evidence: { status: "undefined" } },
  { frame: 1, kind: "signal", id: "signal", evidence: { status: "true" } },
  { frame: 1, kind: "entry", id: "entry-a" },
  { frame: 1, kind: "riskRejected", id: "refusal" },
  { frame: 1, kind: "exit", id: "exit-b" },
  { frame: 3, kind: "riskState", id: "halt" },
  { frame: 4, kind: "entry", id: "entry-c" },
  { frame: 5, kind: "exit", id: "exit-c" },
];

/** Transport-only synthetic snapshots, not purported engine or market output. */
function syntheticData(frameCount = 7, definitions = SYNTHETIC_EVENTS): ReplayData {
  const events: ReplayEvent[] = definitions.map((definition, seq) => ({
    id: definition.id,
    seq,
    frame_index: definition.frame,
    ts: START + definition.frame * 900,
    pool_id: "synthetic-pool",
    candle_index: definition.frame,
    phase: "synthetic",
    kind: definition.kind,
    side: "long",
    price: null,
    pnl_usd: null,
    intent_id: null,
    position_id: null,
    detail: "Synthetic transport test event.",
    evidence: definition.evidence ?? {},
  }));
  let nextEvent = 0;
  const frames: ReplayFrame[] = Array.from({ length: frameCount }, (_, cursor) => {
    const start = nextEvent;
    while (events[nextEvent]?.frame_index === cursor) nextEvent += 1;
    return {
      frame_index: cursor,
      ts: START + cursor * 900,
      close_ts: START + (cursor + 1) * 900,
      active_candles: [],
      account: { ...SYNTHETIC_ACCOUNT, cash_usd: 1_000 + cursor / 10, equity_usd: 1_000 + cursor / 10 },
      positions: [],
      pending_signals: [],
      event_start: start,
      event_end: nextEvent,
      indicator_values: [],
    };
  });
  return {
    descriptor: {
      schema: "replay/v1",
      run_id: "synthetic-transport",
      status: "ready",
      reason: null,
      artifact_hash: "a".repeat(64),
      manifest_hash: "b".repeat(64),
      result_hash: "c".repeat(64),
      engine_version: "synthetic-test",
      recorder_version: "synthetic-test",
      trace_origin: "recorded",
      data_origin: "synthetic",
      base_timeframe: "15m",
      initial_equity_usd: 1_000,
      frame_count: frameCount,
      event_count: events.length,
      pools: [{ pool_id: "synthetic-pool" }],
      chunks: [],
      code_commit: null,
      code_dirty: true,
      candle_hashes: {},
      source_binding: null,
      indicators: [],
      trace_metadata: {},
      strategy: StrategySchema.parse(JSON.parse(source.manifest.strategy)),
      risk_config: source.manifest.risk_config,
      cost_model: source.manifest.cost_model,
      final_metrics: { final_equity_usd: frames.at(-1)?.account.equity_usd ?? 1_000 },
      effective_input: { window_start: START, window_end: frames.at(-1)?.close_ts ?? START, candle_count: frameCount, pools: [] },
    },
    frames,
    events,
  };
}

function apply(actions: readonly ReplayAction[], data = syntheticData()): ReplayState {
  const index = createReplayIndex(data);
  return actions.reduce((state, action) => replayReducer(state, action, index), createReplayState(index.frameCount));
}

class SyntheticClock implements ReplayClockHost {
  time = 0;
  hidden = false;
  nextHandle = 0;
  pending = new Map<number, (timestamp: number) => void>();
  visibilityListeners = new Set<() => void>();
  maxPending = 0;

  now = (): number => this.time;
  isHidden = (): boolean => this.hidden;
  requestFrame = (callback: (timestamp: number) => void): number => {
    this.nextHandle += 1;
    this.pending.set(this.nextHandle, callback);
    this.maxPending = Math.max(this.maxPending, this.pending.size);
    return this.nextHandle;
  };
  cancelFrame = (handle: number): void => { this.pending.delete(handle); };
  subscribeVisibility = (listener: () => void): (() => void) => {
    this.visibilityListeners.add(listener);
    return () => { this.visibilityListeners.delete(listener); };
  };
  setHidden(hidden: boolean): void {
    this.hidden = hidden;
    for (const listener of this.visibilityListeners) listener();
  }
  frame(elapsed: number): void {
    this.time += elapsed;
    const callbacks = [...this.pending.values()];
    this.pending.clear();
    for (const callback of callbacks) callback(this.time);
  }
  advanceBy(elapsed: number, frameMs = 25): void {
    const end = this.time + elapsed;
    while (this.time < end) this.frame(Math.min(frameMs, end - this.time));
  }
}

function scheduled(data = syntheticData(30, SYNTHETIC_EVENTS)) {
  const index = createReplayIndex(data);
  const controller = createReplayController(index);
  const clock = new SyntheticClock();
  const scheduler = createReplayScheduler(controller, clock);
  return { index, controller, clock, scheduler };
}

function renderTransport(overrides: Partial<ReplayControlsProps> = {}): string {
  return renderToString(createElement(ReplayControls, {
    cursor: 0, count: 7, timestamp: START, playing: false, complete: false,
    speed: 1, mode: "continuous",
    onPlayPause: () => {}, onRestart: () => {}, onStep: () => {},
    onTrade: () => {}, onEvent: () => {}, onSeek: () => {},
    onSpeed: () => {}, onMode: () => {}, ...overrides,
  }));
}

describe("replay transport presentation", () => {
  it("renders the shared speed choices without a separate UI speed list", () => {
    // #given the default transport
    // #when its native speed options render
    const values = [...renderTransport().matchAll(/<option value="([\d.]+)"/g)].map((match) => Number(match[1]));
    // #then the UI exposes exactly the supported cadence authority
    expect(values).toEqual(REPLAY_SPEEDS);
  });

  it("keeps native select labels separate from option text", () => {
    // #given native speed and mode selectors
    // #when their visible labels render
    const labels = [...renderTransport().matchAll(/<label\b[^>]*>([^<]+)<\/label>/g)].map((match) => match[1]);
    // #then exact action names do not accidentally include every available option
    expect(labels).toEqual(["Historical progress", "Speed", "Mode"]);
  });

  it("renders the formatted timezone once in the historical clock", () => {
    // #given a timestamp formatter that already includes UTC
    // #when the transport clock renders
    const clock = renderTransport().match(/data-testid="replay-clock">([\s\S]*?)<\/span><\/span>/)?.[1];
    // #then no duplicate timezone is appended
    expect(clock?.match(/UTC/g)?.length).toBe(1);
  });

  it.each([
    { cursor: 0, count: 7, percent: 0, ordinal: 1 },
    { cursor: 3, count: 7, percent: 50, ordinal: 4 },
    { cursor: 6, count: 7, percent: 100, ordinal: 7 },
    { cursor: 0, count: 1, percent: 100, ordinal: 1 },
    { cursor: -1, count: 0, percent: 0, ordinal: 0 },
  ])("labels historical progress accurately for $ordinal of $count", ({ cursor, count, percent, ordinal }) => {
    // #given a reached candle or an empty artifact
    // #when the historical range renders
    const markup = renderTransport({ cursor, count });
    // #then assistive technology receives the same index and percentage as the visible clock
    expect(markup).toContain(`aria-valuetext="Candle ${ordinal} of ${count}, ${percent}%,`);
  });

  it.each([
    { mode: "continuous" as const, label: "Play" },
    { mode: "candle" as const, label: "Step candle" },
    { mode: "trade" as const, label: "Step trade" },
  ])("names the primary $mode action rather than implying timed playback", ({ mode, label }) => {
    // #given a paused playback mode
    // #when its transport renders
    // #then the primary action communicates the operation it performs
    expect(renderTransport({ mode })).toContain(`aria-label="${label}"`);
  });

  it("keeps optional trade jumps inside a closed native popover", () => {
    // #given the standard transport
    // #when its secondary controls render
    const markup = renderTransport();
    // #then trade controls remain available without a permanently expanded second bar
    expect({ trigger: markup.includes('aria-label="More controls"'), popover: markup.includes('popover="auto"'), trades: markup.includes("Previous trade") && markup.includes("Next trade") }).toEqual({ trigger: true, popover: true, trades: true });
  });
});

describe("pure replay transport", () => {
  it("starts an available replay paused on its first immutable snapshot", () => {
    // #given a recorded frame series
    const data = syntheticData();
    // #when a controller is created
    const index = createReplayIndex(data);
    const state = createReplayState(index.frameCount);
    // #then no playback or future selection has started
    expect({ state, sameFrame: frameAt(index, state.cursor) === data.frames[0] }).toEqual({
      state: { cursor: 0, status: "paused", speed: 1, mode: "continuous", selectedEventId: null },
      sameFrame: true,
    });
  });

  it.each([0, 1])("initialises %i frames without automatically playing", (count) => {
    // #given a bounded frame count
    // #when its initial state is made
    const state = createReplayState(count);
    // #then a single frame is paused and no frames are unavailable
    expect([state.cursor, state.status]).toEqual(count === 0 ? [-1, "unavailable"] : [0, "paused"]);
  });

  it.each([-1, NaN, Infinity, 1.5])("refuses an invalid frame count %s", (count) => {
    // #given a non-integral or invalid count
    // #when a state is requested
    // #then it cannot create an invalid cursor
    expect(() => createReplayState(count)).toThrow(RangeError);
  });

  it("plays, pauses and resumes from the same cursor", () => {
    // #given an initial paused replay
    // #when transport controls are applied
    const state = apply([{ type: "play" }, { type: "advance" }, { type: "pause" },
      { type: "advance" }, { type: "play" }, { type: "advance" }]);
    // #then only the two playing advances count
    expect([state.cursor, state.status]).toEqual([2, "playing"]);
  });

  it("finishes exactly on the final snapshot and Play cannot wrap it", () => {
    // #given a playing replay near its end
    // #when it reaches the final frame and Play is pressed again
    const state = apply([{ type: "seek", cursor: 5 }, { type: "play" }, { type: "advance" },
      { type: "advance" }, { type: "play" }]);
    // #then completion remains terminal until a deliberate seek or restart
    expect([state.cursor, state.status]).toEqual([6, "complete"]);
  });

  it("restarts paused while retaining the chosen speed and mode", () => {
    // #given a replay with transport preferences and an event selected
    // #when restarted
    const state = apply([{ type: "setSpeed", speed: 10 }, { type: "setMode", mode: "trade" },
      { type: "selectEvent", eventId: "exit-c" }, { type: "restart" }]);
    // #then only progress and the highlight are reset
    expect(state).toEqual({ cursor: 0, status: "paused", speed: 10, mode: "trade", selectedEventId: null });
  });

  it.each(["continuous", "candle", "trade"] as const)("steps one completed candle in %s mode and pauses", (mode) => {
    // #given a replay in the chosen mode
    // #when stepped forward then backward
    const state = apply([{ type: "play" }, { type: "setMode", mode },
      { type: "stepForward" }, { type: "stepForward" }, { type: "stepBackward" }]);
    // #then stepping is independent of the timer
    expect([state.cursor, state.status]).toEqual([1, "paused"]);
  });

  it.each(["candle", "trade"] as const)("Play advances once without automatically advancing in manual %s mode", (mode) => {
    // #given manual mode
    // #when Play and a clock advance are attempted
    const state = apply([{ type: "setMode", mode }, { type: "play" }, { type: "advance" }]);
    // #then only the explicit Play moves the cursor and manual mode remains paused
    expect([state.cursor, state.status]).toEqual([1, "paused"]);
  });

  it("changing mode while playing pauses immediately", () => {
    // #given continuous playback
    // #when candle mode is selected
    const state = apply([{ type: "play" }, { type: "setMode", mode: "candle" }]);
    // #then there is no running manual-mode cursor
    expect(state.status).toBe("paused");
  });

  it("trade-mode Play uses distinct executed-trade frames and stops at the end", () => {
    // #given several fills share frame one and the last trade precedes the end
    const index = createReplayIndex(syntheticData());
    let state = replayReducer(createReplayState(index.frameCount), { type: "setMode", mode: "trade" }, index);
    const cursors: number[] = [];
    // #when requesting individual trade steps beyond the last fill
    for (let step = 0; step < 5; step += 1) {
      state = replayReducer(state, { type: "play" }, index);
      cursors.push(state.cursor);
    }
    // #then no phantom trade is inferred from a signal or refusal
    expect(cursors).toEqual([1, 4, 5, 6, 6]);
  });

  it.each(["continuous", "candle", "trade"] as const)("manual candle steps never skip an empty frame in %s mode", (mode) => {
    // #given a cursor on a fill with the next fill three frames away
    const index = createReplayIndex(syntheticData());
    const state = apply([{ type: "setMode", mode }, { type: "seek", cursor: 1 }]);
    // #when stepping once in either direction
    const forward = stepReplay(state, 1, index);
    const backward = stepReplay(forward, -1, index);
    // #then candle navigation is independent of trade boundaries and playback mode
    expect([forward.cursor, backward.cursor, forward.status, backward.status]).toEqual([2, 1, "paused", "paused"]);
  });

  it.each(["continuous", "candle", "trade"] as const)("clamps manual candle navigation at both boundaries in %s mode", (mode) => {
    // #given the first and last snapshots
    const index = createReplayIndex(syntheticData());
    const first = apply([{ type: "setMode", mode }]);
    const last = seekReplay(first, 6, index);
    // #when stepping out of the recorded range
    // #then neither direction wraps or points outside the artifact
    expect([stepReplay(first, -1, index).cursor, stepReplay(last, 1, index).cursor]).toEqual([0, 6]);
  });

  it("shares the requested presentation speeds", () => {
    // #given the public speed authority
    // #when its values are inspected independently of generated tests
    // #then the supported range matches the replay controls
    expect(REPLAY_SPEEDS).toEqual([0.5, 1, 2, 5, 10]);
  });

  it.each([-100, 0, 2.9, 6, 100])("clamps a seek to %s and pauses", (cursor) => {
    // #given a playing replay
    const index = createReplayIndex(syntheticData());
    const playing = replayReducer(createReplayState(index.frameCount), { type: "play" }, index);
    // #when seeking
    const state = seekReplay(playing, cursor, index);
    const target = Math.max(0, Math.min(6, Math.trunc(cursor)));
    // #then metrics and time come from the same complete frame
    expect([state.cursor, state.status, frameAt(index, state.cursor)]).toEqual([
      target, target === 6 ? "complete" : "paused", index.data?.frames[target],
    ]);
  });

  it.each([NaN, Infinity, -Infinity])("ignores a non-finite seek %s", (cursor) => {
    // #given a valid state
    const index = createReplayIndex(syntheticData());
    const state = createReplayState(index.frameCount);
    // #when seeking to a non-finite value
    // #then the existing state object is retained
    expect(seekReplay(state, cursor, index)).toBe(state);
  });

  it.each(REPLAY_SPEEDS)("%sx changes cadence only, not the snapshot at a cursor", (speed) => {
    // #given a selected snapshot with non-integral account values
    const data = syntheticData();
    const index = createReplayIndex(data);
    const before = seekReplay(createReplayState(index.frameCount), 3, index);
    Object.freeze(data.frames[3]?.account);
    // #when presentation speed changes
    const after = replayReducer(before, { type: "setSpeed", speed }, index);
    // #then financial state is the same object, not a recalculation
    expect([after.cursor, after.status, after.speed, frameAt(index, after.cursor) === data.frames[3]]).toEqual([
      before.cursor, before.status, speed, true,
    ]);
  });

  it.each([0, -1, 0.25, 3, 4, 8, 20, NaN, Infinity])("refuses unsupported speed %s", (speed) => {
    // #given a valid state
    const index = createReplayIndex(syntheticData());
    const state = createReplayState(index.frameCount);
    // #when an unsupported speed reaches the boundary
    // #then no state changes
    expect(replayReducer(state, { type: "setSpeed", speed }, index)).toBe(state);
  });

  it("rewinding and advancing restores the identical recorded account and positions", () => {
    // #given a frozen target account
    const data = syntheticData();
    const index = createReplayIndex(data);
    const target = frameAt(index, 4);
    Object.freeze(target?.account);
    // #when reaching it by different transport paths
    const state = apply([{ type: "seek", cursor: 4 }, { type: "seek", cursor: 1 },
      { type: "play" }, { type: "advance" }, { type: "advance" }, { type: "advance" }], data);
    // #then restoring snapshots cannot accumulate floating-point drift
    expect(frameAt(index, state.cursor)).toBe(target);
  });

  it("unavailable data makes every transport control inert", () => {
    // #given no available frames
    const data = syntheticData(0, []);
    const index = createReplayIndex(data);
    const initial = createReplayState(0);
    // #when every transport action is attempted
    const actions: ReplayAction[] = [{ type: "play" }, { type: "pause" }, { type: "restart" },
      { type: "seek", cursor: 10 }, { type: "stepForward" }, { type: "stepBackward" },
      { type: "advance" }, { type: "nextTrade" }, { type: "previousTrade" },
      { type: "nextEvent" }, { type: "previousEvent" }, { type: "selectEvent", eventId: "missing" }];
    const state = actions.reduce((current, action) => replayReducer(current, action, index), initial);
    // #then the cursor cannot point at a missing snapshot
    expect({ state, frame: frameAt(index, state.cursor), progress: replayProgress(state, index) }).toEqual({
      state: initial, frame: null, progress: 0,
    });
  });

  it("respects an unavailable descriptor even if stray frames were supplied", () => {
    // #given an artifact explicitly unavailable
    const data = syntheticData();
    data.descriptor.status = "unavailable";
    // #when the index is built
    const index = createReplayIndex(data);
    // #then no accidental frame can be shown
    expect([index.frameCount, frameAt(index, 0), visibleEvents(index, 0)]).toEqual([0, null, []]);
  });

  it("reports bounded progress including a single-frame artifact", () => {
    // #given normal and single-frame artifacts
    const index = createReplayIndex(syntheticData());
    const single = createReplayIndex(syntheticData(1, []));
    // #when progress is read at both boundaries
    // #then it is a fraction, never NaN
    expect([replayProgress(createReplayState(7), index),
      replayProgress(seekReplay(createReplayState(7), 6, index), index),
      replayProgress(createReplayState(1), single)]).toEqual([0, 1, 1]);
  });
});

describe("indexed navigation and reached evidence", () => {
  it("precomputes distinct trade and significant frame boundaries", () => {
    // #given routine rule marks, signals, fills and refusals
    const index = createReplayIndex(syntheticData());
    // #when its navigation arrays are inspected
    // #then routine marks are excluded without losing distinct same-frame events
    expect({ trades: index.tradeFrames, significant: index.significantFrames,
      tradeCount: index.tradeEventIndices.length, significantCount: index.significantEventIndices.length }).toEqual({
      trades: [1, 4, 5], significant: [1, 3, 4, 5], tradeCount: 4, significantCount: 7,
    });
  });

  it.each(["entry", "exit", "liquidation"])("uses the recorder's actual %s kind as a trade boundary", (kind) => {
    // #given one executed boundary in the recorder's vocabulary
    const data = syntheticData(3, [{ frame: 1, kind, id: "executed" }]);
    // #when the navigation index is built
    const index = createReplayIndex(data);
    // #then entries, exits and liquidations are all reachable
    expect(index.tradeFrames).toEqual([1]);
  });

  it("excludes routine checks, untriggered signals and unchanged trails from significant navigation", () => {
    // #given routine evidence alongside an actual changed stop and a refusal
    const data = syntheticData(3, [
      { frame: 0, kind: "riskCheck", id: "check" },
      { frame: 0, kind: "financing", id: "carry" },
      { frame: 0, kind: "signal", id: "false", evidence: { status: "false" } },
      { frame: 0, kind: "signal", id: "skipped", evidence: { status: "notEvaluated" } },
      { frame: 0, kind: "stopUpdated", id: "unchanged", evidence: { changed: false } },
      { frame: 1, kind: "stopUpdated", id: "changed", evidence: { changed: true } },
      { frame: 1, kind: "riskRejected", id: "rejected" },
    ]);
    // #when significant navigation is built
    const index = createReplayIndex(data);
    // #then the complete event log remains available without every routine check becoming a jump
    expect({ significant: index.significantFrames, trades: index.tradeFrames,
      all: visibleEvents(index, 2).length }).toEqual({ significant: [1], trades: [], all: 7 });
  });

  it("navigates same-frame significant events individually in engine order", () => {
    // #given four significant events in one completed frame
    const index = createReplayIndex(syntheticData());
    let state = createReplayState(index.frameCount);
    const reached: (readonly [number, string | null])[] = [];
    // #when moving next, then previous
    for (const type of ["nextEvent", "nextEvent", "nextEvent", "nextEvent", "previousEvent"] as const) {
      state = replayReducer(state, { type }, index);
      reached.push([state.cursor, state.selectedEventId]);
    }
    // #then identical candle timestamps do not collapse audit facts
    expect(reached).toEqual([[1, "signal"], [1, "entry-a"], [1, "refusal"], [1, "exit-b"], [1, "refusal"]]);
  });

  it("trade controls select only executed boundaries, including two in one frame", () => {
    // #given a refusal lies between two fills
    const index = createReplayIndex(syntheticData());
    let state = createReplayState(index.frameCount);
    const selected: (string | null)[] = [];
    // #when navigating trade events
    for (const type of ["nextTrade", "nextTrade", "nextTrade", "previousTrade"] as const) {
      state = replayReducer(state, { type }, index);
      selected.push(state.selectedEventId);
    }
    // #then the refusal is not a trade
    expect(selected).toEqual(["entry-a", "exit-b", "entry-c", "exit-b"]);
  });

  it("selecting a future event explicitly seeks its whole frame and pauses", () => {
    // #given playback at the beginning
    // #when a specific event is explicitly chosen
    const state = apply([{ type: "play" }, { type: "selectEvent", eventId: "exit-c" }]);
    // #then it cannot pair a future highlight with old account values
    expect([state.cursor, state.status, state.selectedEventId]).toEqual([5, "paused", "exit-c"]);
  });

  it("unknown selection does not change playback", () => {
    // #given playback with a valid selection
    const index = createReplayIndex(syntheticData());
    const state = apply([{ type: "play" }]);
    // #when an absent event is selected
    // #then no guessed cursor is used
    expect(replayReducer(state, { type: "selectEvent", eventId: "missing" }, index)).toBe(state);
  });

  it("selection can be cleared without moving the cursor", () => {
    // #given a highlighted reached event
    // #when the highlight is cleared
    const state = apply([{ type: "selectEvent", eventId: "entry-a" }, { type: "selectEvent", eventId: null }]);
    // #then only the selection changes
    expect([state.cursor, state.selectedEventId]).toEqual([1, null]);
  });

  it("moving the cursor clears an obsolete same-frame highlight", () => {
    // #given an event highlighted in frame one
    // #when stepping forward
    const state = apply([{ type: "selectEvent", eventId: "entry-a" }, { type: "stepForward" }]);
    // #then the highlight does not masquerade as a new frame's fact
    expect(state.selectedEventId).toBeNull();
  });

  it("navigation at either end is a stable no-op", () => {
    // #given a selected first or last significant event
    const index = createReplayIndex(syntheticData());
    const first = apply([{ type: "selectEvent", eventId: "signal" }]);
    const last = apply([{ type: "selectEvent", eventId: "exit-c" }]);
    // #when navigating beyond the recorded event list
    // #then neither control wraps
    expect([replayReducer(first, { type: "previousEvent" }, index) === first,
      replayReducer(last, { type: "nextEvent" }, index) === last]).toEqual([true, true]);
  });

  it("exports only events reached by the cursor, even with a forged future selection", () => {
    // #given a cursor before any fill and a future selected id
    const index = createReplayIndex(syntheticData());
    const state = { ...createReplayState(index.frameCount), selectedEventId: "exit-c" };
    // #when selectors feed the historical display
    // #then no future account fact or event is exposed
    expect({ events: visibleEvents(index, 0).map((event) => event.id),
      current: eventsAt(index, 0).map((event) => event.id),
      count: visibleEventCount(index, 0), selected: selectedEventAt(index, state) }).toEqual({
      events: ["warmup"], current: ["warmup"], count: 1, selected: null,
    });
  });

  it("paginates a bounded reached tail rather than scanning the whole artifact", () => {
    // #given the cursor after four same-frame facts
    const index = createReplayIndex(syntheticData());
    // #when a two-event page with one-event offset is selected
    // #then the page is bounded by the reached prefix, not the final event
    expect(visibleEvents(index, 1, 2, 1).map((event) => event.id)).toEqual(["entry-a", "refusal"]);
  });

  it.each([-1, 7, NaN, 0.5])("selectors expose nothing for invalid cursor %s", (cursor) => {
    // #given an invalid cursor
    const index = createReplayIndex(syntheticData());
    // #when selecting evidence
    // #then the caller cannot accidentally show the last frame
    expect([frameAt(index, cursor), visibleEvents(index, cursor), eventsAt(index, cursor)]).toEqual([null, [], []]);
  });

  it("refuses partial data rather than advancing into an unloaded frame", () => {
    // #given a descriptor promising more frames than were loaded
    const data = syntheticData();
    data.descriptor.frame_count += 1;
    // #when preparing playback
    // #then the incomplete artifact cannot be indexed
    expect(() => createReplayIndex(data)).toThrow("requires all recorded frames");
  });

  it("refuses an event range that would expose a future event", () => {
    // #given a malformed boundary in an otherwise typed artifact
    const data = syntheticData();
    const first = data.frames[0];
    if (first === undefined) throw new Error("Synthetic first frame missing.");
    first.event_end = 2;
    // #when preparing playback
    // #then frame membership is checked once before selectors trust ranges
    expect(() => createReplayIndex(data)).toThrow("engine order");
  });

  it("refuses duplicate event identities", () => {
    // #given duplicated ids
    const data = syntheticData();
    const second = data.events[1];
    if (second === undefined) throw new Error("Synthetic event missing.");
    second.id = "warmup";
    // #when building the lookup
    // #then selection cannot resolve to the wrong event
    expect(() => createReplayIndex(data)).toThrow("duplicated");
  });

  it("keeps navigation and event selection bounded over 100,000 frames", () => {
    // #given one synthetic event per frame and an instrumented immutable source
    const count = 100_000;
    const data = syntheticData(count, Array.from({ length: count }, (_, frame) => ({
      frame, kind: frame % 2 === 0 ? "entry" : "riskCheck", id: `synthetic-${frame}`,
    })));
    let reads = 0;
    const indexedData: ReplayData = { ...data, events: new Proxy(data.events, {
      get(target, key, receiver): unknown {
        if (typeof key === "string" && /^\d+$/.test(key)) reads += 1;
        return Reflect.get(target, key, receiver);
      },
    }) };
    const index = createReplayIndex(indexedData);
    reads = 0;
    // #when querying distant cursors repeatedly after the one-time index pass
    for (let query = 0; query < 1_000; query += 1) {
      const cursor = (query * 97) % count;
      const state = seekReplay(createReplayState(count), cursor, index);
      adjacentReplayEvent(index, state, 1, "trade");
      adjacentReplayEvent(index, state, -1, "significant");
      visibleEvents(index, cursor, 5);
    }
    // #then work is bounded by a small visible page, not by total history
    expect(reads).toBeLessThanOrEqual(7_000);
  });
});

describe("elapsed-time scheduling adapter", () => {
  it("owns no animation callback until Play is explicitly requested", () => {
    // #given a newly attached adapter
    const { controller, clock, scheduler } = scheduled();
    // #when wall time advances while paused
    clock.advanceBy(5_000);
    scheduler.dispose();
    // #then the initial cursor has not moved and no callback exists
    expect([controller.getSnapshot().cursor, clock.maxPending]).toEqual([0, 0]);
  });

  it.each(REPLAY_SPEEDS)("advances at two completed candles per second times %s", (speed) => {
    // #given explicit playback at a supported speed
    const { controller, clock, scheduler } = scheduled(syntheticData(100, SYNTHETIC_EVENTS));
    controller.setSpeed(speed);
    controller.play();
    // #when two seconds of visible wall time elapse, including a full quarter-speed interval
    clock.advanceBy(2_000);
    const cursor = controller.getSnapshot().cursor;
    scheduler.dispose();
    // #then speed affects presentation cadence only
    expect(cursor).toBe(4 * speed);
  });

  it.each(REPLAY_SPEEDS)("reaches the exact terminal snapshot at %sx with every frame observed", (speed) => {
    // #given an immutable account series
    const data = syntheticData();
    const { index, controller, clock, scheduler } = scheduled(data);
    const visited: number[] = [];
    const unsubscribe = controller.subscribe(() => {
      const cursor = controller.getSnapshot().cursor;
      if (visited.at(-1) !== cursor) visited.push(cursor);
    });
    controller.setSpeed(speed);
    controller.play();
    // #when playback completes under that cadence
    clock.advanceBy(7_000 / speed);
    const state = controller.getSnapshot();
    unsubscribe();
    scheduler.dispose();
    // #then all facts were reached and final metrics are the recorded oracle
    expect({ visited, status: state.status, final: frameAt(index, state.cursor) === data.frames.at(-1),
      equity: frameAt(index, state.cursor)?.account.equity_usd, pending: clock.pending.size }).toEqual({
      visited: [0, 1, 2, 3, 4, 5, 6], status: "complete", final: true,
      equity: data.descriptor.final_metrics?.final_equity_usd, pending: 0,
    });
  });

  it("repeated play and speed changes never create a second callback", () => {
    // #given an active adapter
    const { controller, clock, scheduler } = scheduled();
    controller.play();
    // #when controls and ticks interleave
    for (let index = 0; index < 20; index += 1) {
      controller.play();
      controller.setSpeed(REPLAY_SPEEDS[index % REPLAY_SPEEDS.length] ?? 1);
      clock.frame(50);
    }
    scheduler.dispose();
    // #then a single resource was sufficient throughout
    expect(clock.maxPending).toBe(1);
  });

  it("a subscriber that pauses and resumes during a tick cannot create a second callback", () => {
    // #given a consumer that responds synchronously to the first reached candle
    const { controller, clock, scheduler } = scheduled();
    let resumed = false;
    controller.subscribe(() => {
      if (!resumed && controller.getSnapshot().cursor === 1) {
        resumed = true;
        controller.pause();
        controller.play();
      }
    });
    controller.play();
    // #when the old callback returns after the consumer has already resumed
    clock.advanceBy(500);
    const pending = clock.pending.size;
    clock.advanceBy(500);
    const cursor = controller.getSnapshot().cursor;
    scheduler.dispose();
    // #then the old tick cannot enqueue a second callback for the new generation
    expect([pending, clock.maxPending, cursor]).toEqual([1, 1, 2]);
  });

  it("resuming discards paused time and any fractional old cadence", () => {
    // #given half a candle interval accumulated
    const { controller, clock, scheduler } = scheduled();
    controller.play();
    clock.advanceBy(250);
    controller.pause();
    // #when a long pause ends and a fresh half interval passes
    clock.advanceBy(10_000);
    controller.play();
    clock.advanceBy(250);
    const before = controller.getSnapshot().cursor;
    clock.advanceBy(250);
    const after = controller.getSnapshot().cursor;
    scheduler.dispose();
    // #then old or hidden time cannot cause a catch-up leap
    expect([before, after]).toEqual([0, 1]);
  });

  it("changing speed starts a new interval without retroactively reweighting elapsed time", () => {
    // #given almost one full interval at normal speed
    const { controller, clock, scheduler } = scheduled();
    controller.play();
    clock.advanceBy(450);
    // #when speed changes to 10x
    controller.setSpeed(10);
    clock.frame(0);
    const immediately = controller.getSnapshot().cursor;
    clock.frame(62.5);
    const afterInterval = controller.getSnapshot().cursor;
    scheduler.dispose();
    // #then old credit was not reweighted into new-speed candles
    expect([immediately, afterInterval]).toEqual([0, 1]);
  });

  it("bounded catch-up visits one frame per callback after a stalled clock", () => {
    // #given fast playback and a sixty-second callback stall
    const { controller, clock, scheduler } = scheduled();
    const visited: number[] = [];
    controller.subscribe(() => {
      if (controller.getSnapshot().status === "playing") visited.push(controller.getSnapshot().cursor);
    });
    controller.setSpeed(10);
    controller.play();
    // #when the stale callback and zero-time catch-up callbacks run
    clock.frame(60_000);
    const afterStall = controller.getSnapshot().cursor;
    for (let frame = 0; frame < 50; frame += 1) clock.frame(0);
    const afterCatchUp = controller.getSnapshot().cursor;
    scheduler.dispose();
    // #then bounded presentation debt is retained and no outcome frame is skipped
    expect({ afterStall, afterCatchUp, visited }).toEqual({
      afterStall: 1, afterCatchUp: 5, visited: [0, 1, 2, 3, 4, 5],
    });
  });

  it.each(REPLAY_SPEEDS)("waits a complete candle interval at %sx", (speed) => {
    // #given an independently enumerated speed and an explicit Play
    const { controller, clock, scheduler } = scheduled();
    controller.setSpeed(speed);
    controller.play();
    const interval = 500 / speed;
    // #when the clock approaches then reaches the first interval
    clock.advanceBy(interval - 1);
    const before = controller.getSnapshot().cursor;
    clock.frame(1);
    const after = controller.getSnapshot().cursor;
    scheduler.dispose();
    // #then no partial candle or early frame is presented
    expect([before, after]).toEqual([0, 1]);
  });

  it.each(["candle", "trade"] as const)("step-through %s Play never schedules an automatic callback", (mode) => {
    // #given an attached scheduler in step-through mode
    const { controller, clock, scheduler } = scheduled();
    controller.setMode(mode);
    // #when two explicit steps are separated by substantial wall time
    controller.play();
    clock.advanceBy(10_000);
    controller.play();
    clock.advanceBy(10_000);
    const state = controller.getSnapshot();
    scheduler.dispose();
    // #then each press performs one mode-specific step without clock resources
    expect([state.cursor, state.status, clock.maxPending]).toEqual([mode === "candle" ? 2 : 4, "paused", 0]);
  });

  it("hiding the tab pauses and cancels; showing it never resumes", () => {
    // #given visible playback
    const { controller, clock, scheduler } = scheduled();
    controller.play();
    clock.advanceBy(500);
    // #when the tab hides then returns much later
    clock.setHidden(true);
    clock.advanceBy(60_000);
    clock.setHidden(false);
    clock.advanceBy(1_000);
    const state = controller.getSnapshot();
    scheduler.dispose();
    // #then the visible cursor remains where the tab paused
    expect([state.status, state.cursor, clock.pending.size]).toEqual(["paused", 1, 0]);
  });

  it("does not start a timer if Play is requested while hidden", () => {
    // #given a hidden document
    const { controller, clock, scheduler } = scheduled();
    clock.setHidden(true);
    // #when Play is requested
    controller.play();
    const state = controller.getSnapshot();
    scheduler.dispose();
    // #then no unseen playback starts
    expect([state.status, clock.maxPending]).toEqual(["paused", 0]);
  });

  it("enabling reduced motion pauses; clearing it does not resume", () => {
    // #given normal playback
    const { controller, clock, scheduler } = scheduled();
    controller.play();
    // #when either motion source becomes reduced, then clears
    scheduler.setReducedMotion(true);
    scheduler.setReducedMotion(false);
    clock.advanceBy(10_000);
    const state = controller.getSnapshot();
    scheduler.dispose();
    // #then clearing a safety preference is not an implicit Play
    expect([state.status, state.cursor, clock.pending.size]).toEqual(["paused", 0, 0]);
  });

  it("reduced motion retains explicit Play and manual stepping", () => {
    // #given reduced motion before the user starts
    const { controller, clock, scheduler } = scheduled();
    scheduler.setReducedMotion(true);
    controller.stepForward();
    // #when the user explicitly requests playback
    controller.play();
    scheduler.setReducedMotion(true);
    clock.advanceBy(500);
    const state = controller.getSnapshot();
    scheduler.dispose();
    // #then a stable preference does not disable deliberate controls
    expect([state.status, state.cursor]).toEqual(["playing", 2]);
  });

  it.each(["system", "preference"] as const)("enabling the %s source pauses even when the other source was already reduced", (source) => {
    // #given one reduced-motion source and a later explicit Play
    const { controller, clock, scheduler } = scheduled();
    const other = source === "system" ? "preference" : "system";
    scheduler.setReducedMotion(true, other);
    controller.play();
    // #when the second source becomes true
    scheduler.setReducedMotion(true, source);
    clock.advanceBy(1_000);
    const state = controller.getSnapshot();
    scheduler.dispose();
    // #then either source can pause an explicitly resumed replay
    expect([state.status, state.cursor]).toEqual(["paused", 0]);
  });

  it("clearing one reduced-motion source does not resume or interrupt an explicit Play", () => {
    // #given both sources reduced and playback explicitly resumed
    const { controller, clock, scheduler } = scheduled();
    scheduler.setReducedMotion(true, "system");
    scheduler.setReducedMotion(true, "preference");
    controller.play();
    // #when one source clears while the other remains true
    scheduler.setReducedMotion(false, "preference");
    scheduler.setReducedMotion(true, "system");
    clock.advanceBy(500);
    const state = controller.getSnapshot();
    scheduler.dispose();
    // #then only an enable transition is an automatic pause
    expect([state.status, state.cursor]).toEqual(["playing", 1]);
  });

  it("manual mode changes and seek cancel a running callback immediately", () => {
    // #given a running timer
    const { controller, clock, scheduler } = scheduled();
    controller.play();
    // #when changing mode, then seeking after another explicit Play
    controller.setMode("trade");
    const afterMode = clock.pending.size;
    controller.setMode("continuous");
    controller.play();
    controller.seek(3);
    const afterSeek = clock.pending.size;
    scheduler.dispose();
    // #then neither manual transport operation leaves background playback running
    expect([afterMode, afterSeek]).toEqual([0, 0]);
  });

  it("disposal pauses and removes both the callback and visibility subscription", () => {
    // #given a live adapter and a queued callback
    const { controller, clock, scheduler } = scheduled();
    controller.play();
    const lateCallback = [...clock.pending.values()][0];
    // #when unmount cleanup runs twice and a cancelled callback arrives late
    scheduler.dispose();
    scheduler.dispose();
    lateCallback?.(1_000);
    // #then cleanup is idempotent and a stale callback cannot advance state
    expect([controller.getSnapshot().status, controller.getSnapshot().cursor,
      clock.pending.size, clock.visibilityListeners.size]).toEqual(["paused", 0, 0, 0]);
  });

  it("ignores an old callback after pause and a subsequent resume", () => {
    // #given a callback from an earlier playing generation
    const { controller, clock, scheduler } = scheduled();
    controller.play();
    const oldCallback = [...clock.pending.values()][0];
    controller.pause();
    // #when a new generation starts and the cancelled callback arrives
    controller.play();
    oldCallback?.(20_000);
    const cursor = controller.getSnapshot().cursor;
    const pending = clock.pending.size;
    scheduler.dispose();
    // #then it cannot cancel or advance the new generation
    expect([cursor, pending, clock.maxPending]).toEqual([0, 1, 1]);
  });

  it("data identity replacement cancels the old adapter and starts the new one paused", () => {
    // #given an old artifact playing
    const old = scheduled();
    old.controller.play();
    const lateCallback = [...old.clock.pending.values()][0];
    // #when the hook's identity boundary cleans up and creates the next store
    old.scheduler.dispose();
    const nextData = syntheticData();
    nextData.descriptor.artifact_hash = "d".repeat(64);
    const next = scheduled(nextData);
    lateCallback?.(1_000);
    const result = [old.clock.pending.size, old.clock.visibilityListeners.size,
      next.controller.getSnapshot(), next.clock.pending.size];
    next.scheduler.dispose();
    // #then state and resources cannot leak between artifacts
    expect(result).toEqual([0, 0, createReplayState(nextData.frames.length), 0]);
  });

  it("server-renders the hook paused without touching browser resources", () => {
    // #given no window, document, storage or animation clock in the node environment
    const data = syntheticData();
    function Probe(): string {
      const playback = useReplay(data);
      return `${playback.state.status}:${playback.state.cursor}:${playback.reducedMotion}`;
    }
    // #when the hook is rendered on the server
    const markup = renderToString(createElement(Probe));
    // #then hydration has a deterministic paused snapshot
    expect(markup).toBe("paused:0:false");
  });

  it("unsubscribed store consumers receive no subsequent updates", () => {
    // #given a store consumer that has detached
    const controller = createReplayController(createReplayIndex(syntheticData()));
    const notifications: ReplayState[] = [];
    const unsubscribe = controller.subscribe(() => notifications.push(controller.getSnapshot()));
    unsubscribe();
    // #when transport state changes
    controller.play();
    controller.dispatch({ type: "advance" });
    // #then a removed subscriber is never called
    expect(notifications).toEqual([]);
  });

  it("a direct pure advance cannot move a paused state", () => {
    // #given a paused state
    const index = createReplayIndex(syntheticData());
    const state = createReplayState(index.frameCount);
    // #when a stale clock dispatch arrives
    // #then it is harmless even before scheduler cancellation
    expect(advanceReplay(state, index)).toBe(state);
  });
});
