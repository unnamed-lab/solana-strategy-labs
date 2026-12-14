import {
  REPLAY_SPEEDS,
  adjacentReplayEvent,
  createReplayState,
  frameAt,
  lowerBound,
} from "./state";
import type { ReplayIndex, ReplayMode, ReplayState } from "./state";

export { REPLAY_SPEEDS, createReplayState } from "./state";
export type { ReplayMode, ReplaySpeed, ReplayState } from "./state";

export const REPLAY_CANDLES_PER_SECOND = 2;

export type ReplayAction =
  | { type: "play" | "pause" | "restart" | "stepForward" | "stepBackward" | "advance"
      | "previousTrade" | "nextTrade" | "previousEvent" | "nextEvent" }
  | { type: "seek"; cursor: number }
  | { type: "setSpeed"; speed: number }
  | { type: "setMode"; mode: ReplayMode }
  | { type: "selectEvent"; eventId: string | null };

function atCursor(
  state: ReplayState,
  cursor: number,
  index: ReplayIndex,
  playing = false,
  selectedEventId: string | null = null,
): ReplayState {
  const status = cursor === index.frameCount - 1 && !index.data?.buffering ? "complete" : playing ? "playing" : "paused";
  return state.cursor === cursor && state.status === status && state.selectedEventId === selectedEventId
    ? state : { ...state, cursor, status, selectedEventId };
}

export function seekReplay(state: ReplayState, cursor: number, index: ReplayIndex): ReplayState {
  if (index.frameCount === 0 || !Number.isFinite(cursor)) return state;
  return atCursor(state, Math.max(0, Math.min(index.frameCount - 1, Math.trunc(cursor))), index);
}

export function stepReplay(state: ReplayState, direction: -1 | 1, index: ReplayIndex): ReplayState {
  if (index.frameCount === 0) return state;
  return seekReplay(state, state.cursor + direction, index);
}

/** One reached snapshot per advance, even when a clock has fallen behind. */
export function advanceReplay(state: ReplayState, index: ReplayIndex): ReplayState {
  if (state.status !== "playing" || state.mode !== "continuous" || index.frameCount === 0) return state;
  return atCursor(state, Math.min(index.frameCount - 1, state.cursor + 1), index, true);
}

export function selectReplayEvent(
  state: ReplayState,
  eventId: string | null,
  index: ReplayIndex,
): ReplayState {
  if (eventId === null) {
    return state.selectedEventId === null ? state : { ...state, selectedEventId: null };
  }
  const eventIndex = index.eventIndexById.get(eventId);
  const event = eventIndex === undefined ? undefined : index.data?.events[eventIndex];
  return event === undefined ? state : atCursor(state, event.frame_index, index, false, event.id);
}

export function replayReducer(state: ReplayState, action: ReplayAction, index: ReplayIndex): ReplayState {
  switch (action.type) {
    case "setSpeed": {
      const speed = REPLAY_SPEEDS.find((value) => value === action.speed);
      return speed === undefined || speed === state.speed ? state : { ...state, speed };
    }
    case "setMode":
      if (!["continuous", "candle", "trade"].includes(action.mode) || action.mode === state.mode) return state;
      return {
        ...state,
        mode: action.mode,
        status: state.status === "playing" ? "paused" : state.status,
      };
    case "play":
      if (state.status === "unavailable" || state.status === "complete") return state;
      if (state.mode === "candle") return stepReplay(state, 1, index);
      if (state.mode === "trade") {
        const slot = lowerBound(index.tradeFrames, state.cursor + 1);
        return seekReplay(state, index.tradeFrames[slot] ?? index.frameCount - 1, index);
      }
      return atCursor(state, state.cursor, index, true, state.selectedEventId);
    case "pause":
      return state.status === "playing" ? { ...state, status: "paused" } : state;
    case "restart":
      return { ...createReplayState(index.frameCount), speed: state.speed, mode: state.mode };
    case "seek":
      return seekReplay(state, action.cursor, index);
    case "stepForward":
      return stepReplay(state, 1, index);
    case "stepBackward":
      return stepReplay(state, -1, index);
    case "advance":
      return advanceReplay(state, index);
    case "selectEvent":
      return selectReplayEvent(state, action.eventId, index);
    case "previousTrade":
    case "nextTrade":
    case "previousEvent":
    case "nextEvent": {
      const direction = action.type.startsWith("previous") ? -1 : 1;
      const kind = action.type.endsWith("Trade") ? "trade" : "significant";
      const event = adjacentReplayEvent(index, state, direction, kind);
      return event === null ? state : selectReplayEvent(state, event.id, index);
    }
  }
}

export function replayProgress(state: ReplayState, index: ReplayIndex): number {
  if (frameAt(index, state.cursor) === null) return 0;
  return index.frameCount <= 1 ? 1 : state.cursor / (index.frameCount - 1);
}
