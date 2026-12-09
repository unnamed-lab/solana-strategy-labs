import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { ReplayControls, type ReplayControlsProps } from "@/components/replay/replay-controls";
import { ReplayTimeline } from "@/components/replay/replay-timeline";
import type { ReplayEvent } from "@/lib/contract/replay";

const TIMESTAMP = 1_788_220_800;
const NOOP = (): void => {};

function controls(overrides: Partial<ReplayControlsProps> = {}): string {
  return renderToStaticMarkup(createElement(ReplayControls, {
    cursor: 0, count: 8, timestamp: TIMESTAMP, playing: false, complete: false,
    speed: 1, mode: "continuous", onPlayPause: NOOP, onRestart: NOOP,
    onStep: NOOP, onTrade: NOOP, onEvent: NOOP, onSeek: NOOP,
    onSpeed: NOOP, onMode: NOOP, ...overrides,
  }));
}

function recordedEvent(seq: number, kind = "entry"): ReplayEvent {
  return {
    id: `event-${seq}`, seq, frame_index: seq, ts: TIMESTAMP + seq * 900,
    pool_id: "synthetic-pool", candle_index: seq, phase: "open", kind,
    side: "long", price: 100 + seq, pnl_usd: null, intent_id: null,
    position_id: "synthetic-position", detail: `Recorded event ${seq}`, evidence: {},
  };
}

describe("compact replay transport", () => {
  it.each([
    { mode: "continuous" as const, label: "Play" },
    { mode: "candle" as const, label: "Step candle" },
    { mode: "trade" as const, label: "Step trade" },
  ])("gives the $mode icon button its actual accessible action", ({ mode, label }) => {
    // #given a paused transport in the requested mode
    // #when the icon-only action renders
    const markup = controls({ mode });
    // #then its accessible name describes what the controller will do
    expect(markup).toContain(`aria-label="${label}"`);
  });

  it("keeps all event and trade navigation in a closed native popover", () => {
    // #given a compact transport
    // #when its secondary navigation renders
    const markup = controls();
    const popover = markup.slice(markup.indexOf('popover="auto"'));
    // #then controls remain available without a permanent second row
    expect(["Previous event", "Next event", "Previous trade", "Next trade"].every((label) => popover.includes(label))).toBe(true);
  });

  it("reflects trade stepping in the step-by-step segment", () => {
    // #given real trade mode selected through the native mode selector
    // #when the compact segment renders
    const markup = controls({ mode: "trade" });
    // #then step-by-step is selected rather than a decorative local mode
    expect(markup).toMatch(/aria-pressed="true"[^>]*>Step-by-step<\/button>/);
  });

  it("keeps an empty artifact's native slider at zero", () => {
    // #given an unavailable replay
    // #when its bounded native range renders
    const range = controls({ count: 0, cursor: -1, timestamp: null }).match(/<input[^>]*type="range"[^>]*>/)?.[0];
    // #then no invalid negative range value can be emitted
    expect(range).toMatch(/value="0"/);
  });
});

describe("compact reached event table", () => {
  it("does not render future events into the visible table", () => {
    // #given one reached and one future recorded event
    const events = [recordedEvent(0), recordedEvent(1, "exit")];
    // #when the close has reached only sequence zero
    const markup = renderToStaticMarkup(createElement(ReplayTimeline, { events, endSeq: 1, selectedId: null, onSelect: NOOP }));
    // #then the future detail remains absent
    expect(markup).not.toContain("Recorded event 1");
  });

  it("preserves selected-event state and its context relationship", () => {
    // #given a reached selected event
    const event = recordedEvent(0);
    // #when its table row renders
    const markup = renderToStaticMarkup(createElement(ReplayTimeline, { events: [event], endSeq: 1, selectedId: event.id, onSelect: NOOP }));
    // #then assistive technology can identify selection and the controlled panel
    expect(markup).toContain('aria-pressed="true" aria-controls="replay-context"');
  });

  it("limits the first table page to eight reached entries", () => {
    // #given more reached events than the compact page size
    const events = Array.from({ length: 12 }, (_, seq) => recordedEvent(seq));
    // #when the latest page renders
    const markup = renderToStaticMarkup(createElement(ReplayTimeline, { events, endSeq: 12, selectedId: null, onSelect: NOOP }));
    // #then only eight selectable event rows are in the table
    expect(markup.match(/aria-controls="replay-context"/g)).toHaveLength(8);
  });

  it("offers a replay-control fallback when no event is reached", () => {
    // #given no reached events
    // #when the empty timeline renders
    const markup = renderToStaticMarkup(createElement(ReplayTimeline, { events: [], endSeq: 0, selectedId: null, onSelect: NOOP }));
    // #then the user has a next action instead of a blank panel
    expect(markup).toContain("Go to replay controls");
  });
});
