"use client";

import { useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";

import type { ReplayData, ReplayEvent, ReplayFrame } from "@/lib/contract/replay";
import { REDUCE_MOTION_KEY, usePreference } from "@/lib/prefs";
import { useMediaQuery } from "@/lib/use-media-query";

import { REPLAY_CANDLES_PER_SECOND, replayProgress, replayReducer } from "./controller";
import type { ReplayAction } from "./controller";
import {
  adjacentReplayEvent,
  createReplayIndex,
  createReplayState,
  eventsAt,
  frameAt,
  selectedEventAt,
  visibleEventCount,
  visibleEvents,
} from "./state";
import type { ReplayIndex, ReplayMode, ReplayState } from "./state";

export interface ReplayControls {
  play: () => void;
  pause: () => void;
  restart: () => void;
  stepForward: () => void;
  stepBackward: () => void;
  seek: (cursor: number) => void;
  setSpeed: (speed: number) => void;
  setMode: (mode: ReplayMode) => void;
  previousTrade: () => void;
  nextTrade: () => void;
  previousEvent: () => void;
  nextEvent: () => void;
  selectEvent: (eventId: string | null) => void;
}

export interface ReplayController extends ReplayControls {
  extend: (next: ReplayIndex) => void;
  getSnapshot: () => ReplayState;
  getServerSnapshot: () => ReplayState;
  subscribe: (listener: () => void) => () => void;
  dispatch: (action: ReplayAction) => void;
}

/** A local external store, with no browser resources until a scheduler attaches. */
export function createReplayController(index: ReplayIndex): ReplayController {
  const initial = createReplayState(index.frameCount);
  let state = initial;
  const listeners = new Set<() => void>();
  const dispatch = (action: ReplayAction): void => {
    const next = replayReducer(state, action, index);
    if (next === state) return;
    state = next;
    for (const listener of listeners) listener();
  };
  return {
    extend: (next) => {
      if (next === index) return;
      if (index.data?.descriptor !== next.data?.descriptor || !index.data?.buffering || next.frameCount < index.frameCount) {
        state = createReplayState(next.frameCount);
        index = next;
        for (const listener of listeners) listener();
      } else {
        index = next;
      }
    },
    getSnapshot: () => state,
    getServerSnapshot: () => initial,
    subscribe: (listener) => {
      listeners.add(listener);
      return () => { listeners.delete(listener); };
    },
    dispatch,
    play: () => dispatch({ type: "play" }),
    pause: () => dispatch({ type: "pause" }),
    restart: () => dispatch({ type: "restart" }),
    stepForward: () => dispatch({ type: "stepForward" }),
    stepBackward: () => dispatch({ type: "stepBackward" }),
    seek: (cursor) => dispatch({ type: "seek", cursor }),
    setSpeed: (speed) => dispatch({ type: "setSpeed", speed }),
    setMode: (mode) => dispatch({ type: "setMode", mode }),
    previousTrade: () => dispatch({ type: "previousTrade" }),
    nextTrade: () => dispatch({ type: "nextTrade" }),
    previousEvent: () => dispatch({ type: "previousEvent" }),
    nextEvent: () => dispatch({ type: "nextEvent" }),
    selectEvent: (eventId) => dispatch({ type: "selectEvent", eventId }),
  };
}

export interface ReplayClockHost {
  now: () => number;
  requestFrame: (callback: (timestamp: number) => void) => number;
  cancelFrame: (handle: number) => void;
  isHidden: () => boolean;
  subscribeVisibility: (listener: () => void) => () => void;
}

export type ReplayMotionSource = "system" | "preference";

export interface ReplayScheduler {
  setReducedMotion: (reduced: boolean, source?: ReplayMotionSource) => void;
  dispose: () => void;
}

export const MAX_REPLAY_ELAPSED_MS = 250;

/** Wall time controls cadence only. A delayed callback never leaps over a frame. */
export function createReplayScheduler(controller: ReplayController, host: ReplayClockHost): ReplayScheduler {
  let disposed = false;
  let running = false;
  let handle: number | null = null;
  let generation = 0;
  let lastTime = 0;
  let elapsed = 0;
  const motionSources = { system: false, preference: false };
  let previous = controller.getSnapshot();

  function stop(): void {
    generation += 1;
    running = false;
    if (handle !== null) host.cancelFrame(handle);
    handle = null;
    elapsed = 0;
  }

  function request(): void {
    if (handle !== null || !running || disposed) return;
    const currentGeneration = generation;
    handle = host.requestFrame((timestamp) => {
      if (disposed || !running || currentGeneration !== generation) return;
      handle = null;
      if (host.isHidden()) {
        controller.pause();
        return;
      }
      const interval = 1_000 / (REPLAY_CANDLES_PER_SECOND * controller.getSnapshot().speed);
      const delta = Number.isFinite(timestamp) ? Math.max(0, timestamp - lastTime) : 0;
      lastTime = Number.isFinite(timestamp) ? Math.max(timestamp, lastTime) : lastTime;
      elapsed = Math.min(Math.max(interval, MAX_REPLAY_ELAPSED_MS),
        elapsed + Math.min(delta, MAX_REPLAY_ELAPSED_MS));
      if (elapsed >= interval) {
        elapsed -= interval;
        controller.dispatch({ type: "advance" });
      }
      if (running && !disposed) request();
    });
  }

  function synchronise(): void {
    if (disposed) return;
    const current = controller.getSnapshot();
    const speedChanged = previous.speed !== current.speed;
    previous = current;
    if (current.status !== "playing" || current.mode !== "continuous") {
      stop();
    } else if (host.isHidden()) {
      controller.pause();
    } else if (!running) {
      running = true;
      lastTime = host.now();
      elapsed = 0;
      request();
    } else if (speedChanged) {
      lastTime = host.now();
      elapsed = 0;
    }
  }

  const unsubscribe = controller.subscribe(synchronise);
  const unsubscribeVisibility = host.subscribeVisibility(() => {
    if (host.isHidden()) controller.pause();
  });
  synchronise();
  return {
    setReducedMotion: (reduced, source = "system") => {
      if (disposed) return;
      if (reduced && !motionSources[source]) controller.pause();
      motionSources[source] = reduced;
    },
    dispose: () => {
      if (disposed) return;
      disposed = true;
      stop();
      unsubscribe();
      unsubscribeVisibility();
      controller.pause();
    },
  };
}

function browserClockHost(): ReplayClockHost {
  return {
    now: () => performance.now(),
    requestFrame: (callback) => window.requestAnimationFrame(callback),
    cancelFrame: (handle) => window.cancelAnimationFrame(handle),
    isHidden: () => document.hidden,
    subscribeVisibility: (listener) => {
      document.addEventListener("visibilitychange", listener);
      return () => document.removeEventListener("visibilitychange", listener);
    },
  };
}

export interface ReplayPlayback extends ReplayControls {
  state: ReplayState;
  index: ReplayIndex;
  frame: ReplayFrame | null;
  events: readonly ReplayEvent[];
  currentEvents: readonly ReplayEvent[];
  selectedEvent: ReplayEvent | null;
  visibleEventCount: number;
  progress: number;
  reducedMotion: boolean;
  canPlay: boolean;
  canStepForward: boolean;
  canStepBackward: boolean;
  hasPreviousTrade: boolean;
  hasNextTrade: boolean;
  hasPreviousEvent: boolean;
  hasNextEvent: boolean;
}

/** Immutable data replacement resets paused; key the route by artifact_hash too. */
export function useReplay(data: ReplayData | null): ReplayPlayback {
  const index = useMemo(() => createReplayIndex(data), [data]);
  const [controller] = useState(() => createReplayController(index));
  useLayoutEffect(() => { controller.extend(index); }, [controller, index]);
  const state = useSyncExternalStore(controller.subscribe, controller.getSnapshot, controller.getServerSnapshot);
  const [savedMotion] = usePreference(REDUCE_MOTION_KEY, "false");
  const systemMotion = useMediaQuery("(prefers-reduced-motion: reduce)");
  const reducedMotion = savedMotion === "true" || systemMotion;
  const scheduler = useRef<ReplayScheduler | null>(null);

  useEffect(() => {
    const attached = createReplayScheduler(controller, browserClockHost());
    scheduler.current = attached;
    return () => {
      attached.dispose();
      if (scheduler.current === attached) scheduler.current = null;
    };
  }, [controller]);

  useEffect(() => {
    scheduler.current?.setReducedMotion(systemMotion, "system");
    scheduler.current?.setReducedMotion(savedMotion === "true", "preference");
  }, [controller, savedMotion, systemMotion]);

  return {
    ...controller,
    state,
    index,
    frame: frameAt(index, state.cursor),
    events: visibleEvents(index, state.cursor),
    currentEvents: eventsAt(index, state.cursor),
    selectedEvent: selectedEventAt(index, state),
    visibleEventCount: visibleEventCount(index, state.cursor),
    progress: replayProgress(state, index),
    reducedMotion,
    canPlay: state.mode === "continuous" && state.cursor >= 0 && state.cursor < index.frameCount - 1,
    canStepForward: state.cursor >= 0 && state.cursor < index.frameCount - 1,
    canStepBackward: state.cursor > 0,
    hasPreviousTrade: adjacentReplayEvent(index, state, -1, "trade") !== null,
    hasNextTrade: adjacentReplayEvent(index, state, 1, "trade") !== null,
    hasPreviousEvent: adjacentReplayEvent(index, state, -1, "significant") !== null,
    hasNextEvent: adjacentReplayEvent(index, state, 1, "significant") !== null,
  };
}
