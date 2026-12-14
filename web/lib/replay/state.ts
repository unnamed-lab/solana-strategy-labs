import type { ReplayData, ReplayEvent, ReplayFrame } from "@/lib/contract/replay";

export const REPLAY_SPEEDS = [0.5, 1, 2, 5, 10] as const;
export type ReplaySpeed = (typeof REPLAY_SPEEDS)[number];
export type ReplayMode = "continuous" | "candle" | "trade";

export interface ReplayState {
  cursor: number;
  status: "paused" | "playing" | "complete" | "unavailable";
  speed: ReplaySpeed;
  mode: ReplayMode;
  selectedEventId: string | null;
}

export interface ReplayIndex {
  readonly data: ReplayData | null;
  readonly frameCount: number;
  readonly eventIndexById: ReadonlyMap<string, number>;
  readonly tradeEventIndices: readonly number[];
  readonly significantEventIndices: readonly number[];
  readonly tradeFrames: readonly number[];
  readonly significantFrames: readonly number[];
}

const TRADE_EVENT_KINDS = new Set(["entry", "exit", "liquidation"]);
const ROUTINE_EVENT_KINDS = new Set(["riskCheck", "financing"]);
export const DEFAULT_VISIBLE_EVENT_LIMIT = 100;

export function createReplayState(frameCount: number): ReplayState {
  if (!Number.isSafeInteger(frameCount) || frameCount < 0) {
    throw new RangeError("Replay frame count must be a non-negative integer.");
  }
  return {
    cursor: frameCount > 0 ? 0 : -1,
    status: frameCount > 0 ? "paused" : "unavailable",
    speed: 1,
    mode: "continuous",
    selectedEventId: null,
  };
}

export function isTradeReplayEvent(event: ReplayEvent): boolean {
  return TRADE_EVENT_KINDS.has(event.kind);
}

export function isSignificantReplayEvent(event: ReplayEvent): boolean {
  if (event.kind === "signal") return event.evidence.status === "true";
  if (event.kind === "stopUpdated") return event.evidence.changed !== false;
  return !ROUTINE_EVENT_KINDS.has(event.kind);
}

/** Build once for a complete, validated, immutable artifact, not on each tick. */
export function createReplayIndex(data: ReplayData | null): ReplayIndex {
  const eventIndexById = new Map<string, number>();
  const tradeEventIndices: number[] = [];
  const significantEventIndices: number[] = [];
  const tradeFrames: number[] = [];
  const significantFrames: number[] = [];
  const empty: ReplayIndex = {
    data, frameCount: 0, eventIndexById, tradeEventIndices, significantEventIndices,
    tradeFrames, significantFrames,
  };
  if (data === null || data.descriptor.status !== "ready") return empty;
  if (data.buffering ? data.frames.length >= data.descriptor.frame_count || data.events.length > data.descriptor.event_count
    : data.frames.length !== data.descriptor.frame_count || data.events.length !== data.descriptor.event_count) {
    throw new Error("Replay requires all recorded frames and events before playback.");
  }

  let nextEvent = 0;
  let previousSequence = -1;
  for (let cursor = 0; cursor < data.frames.length; cursor += 1) {
    const frame = data.frames[cursor];
    if (frame === undefined || frame.frame_index !== cursor
      || frame.event_start !== nextEvent || frame.event_end < nextEvent
      || frame.event_end > data.events.length) {
      throw new Error("Replay frames or event ranges are incomplete or out of order.");
    }
    for (let eventIndex = nextEvent; eventIndex < frame.event_end; eventIndex += 1) {
      const event = data.events[eventIndex];
      if (event === undefined || event.frame_index !== cursor
        || event.seq <= previousSequence || eventIndexById.has(event.id)) {
        throw new Error("Replay events are incomplete, duplicated or out of engine order.");
      }
      previousSequence = event.seq;
      eventIndexById.set(event.id, eventIndex);
      if (isTradeReplayEvent(event)) {
        tradeEventIndices.push(eventIndex);
        if (tradeFrames.at(-1) !== cursor) tradeFrames.push(cursor);
      }
      if (isSignificantReplayEvent(event)) {
        significantEventIndices.push(eventIndex);
        if (significantFrames.at(-1) !== cursor) significantFrames.push(cursor);
      }
    }
    nextEvent = frame.event_end;
  }
  if (nextEvent !== data.events.length) {
    throw new Error("Replay contains events outside its completed frames.");
  }
  return { ...empty, frameCount: data.frames.length };
}

export function frameAt(index: ReplayIndex, cursor: number): ReplayFrame | null {
  if (!Number.isInteger(cursor) || cursor < 0 || cursor >= index.frameCount) return null;
  return index.data?.frames[cursor] ?? null;
}

export function visibleEventCount(index: ReplayIndex, cursor: number): number {
  return frameAt(index, cursor)?.event_end ?? 0;
}

/** A bounded, paginatable tail of reached events. No scan of future events. */
export function visibleEvents(
  index: ReplayIndex,
  cursor: number,
  limit = DEFAULT_VISIBLE_EVENT_LIMIT,
  offset = 0,
): readonly ReplayEvent[] {
  if (!Number.isFinite(limit) || !Number.isFinite(offset) || limit <= 0 || offset < 0) {
    return [];
  }
  const end = Math.max(0, visibleEventCount(index, cursor) - Math.trunc(offset));
  return index.data?.events.slice(Math.max(0, end - Math.trunc(limit)), end) ?? [];
}

export function eventsAt(index: ReplayIndex, cursor: number): readonly ReplayEvent[] {
  const frame = frameAt(index, cursor);
  return frame === null ? [] : index.data?.events.slice(frame.event_start, frame.event_end) ?? [];
}

export function selectedEventAt(index: ReplayIndex, state: ReplayState): ReplayEvent | null {
  if (state.selectedEventId === null || frameAt(index, state.cursor) === null) return null;
  const eventIndex = index.eventIndexById.get(state.selectedEventId);
  if (eventIndex === undefined) return null;
  const event = index.data?.events[eventIndex];
  return event !== undefined && event.frame_index <= state.cursor ? event : null;
}

export function lowerBound(values: readonly number[], target: number): number {
  let start = 0;
  let end = values.length;
  while (start < end) {
    const middle = start + Math.floor((end - start) / 2);
    if ((values[middle] ?? Infinity) < target) start = middle + 1;
    else end = middle;
  }
  return start;
}

/** Engine sequence, not timestamp, distinguishes several events in one frame. */
export function adjacentReplayEvent(
  index: ReplayIndex,
  state: ReplayState,
  direction: -1 | 1,
  kind: "trade" | "significant",
): ReplayEvent | null {
  if (frameAt(index, state.cursor) === null || index.data === null) return null;
  const candidates = kind === "trade" ? index.tradeEventIndices : index.significantEventIndices;
  const selected = selectedEventAt(index, state);
  const selectedIndex = selected?.frame_index === state.cursor
    ? index.eventIndexById.get(selected.id) : undefined;
  const frame = index.data.frames[state.cursor];
  if (frame === undefined) return null;
  const boundary = selectedIndex === undefined
    ? (direction === 1 ? frame.event_start : frame.event_end)
    : selectedIndex + (direction === 1 ? 1 : 0);
  const slot = lowerBound(candidates, boundary) - (direction === -1 ? 1 : 0);
  const eventIndex = candidates[slot];
  return eventIndex === undefined ? null : index.data.events[eventIndex] ?? null;
}
