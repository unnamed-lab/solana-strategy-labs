import { readFile } from "node:fs/promises";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";

import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeAll, describe, expect, it } from "vitest";

import { DecisionPanel } from "@/components/replay/decision-panel";
import { PositionPanel } from "@/components/replay/position-panel";
import { TradeLifecycle } from "@/components/replay/trade-lifecycle";
import { ReplayFramesResponseSchema, type ReplayEvent, type ReplayFrame } from "@/lib/contract/replay";
import {
  buildReplayEvidenceIndex,
  reachedTradeLifecycles,
  recordedDecisionReason,
  recordedRuleStatus,
  replayIndicatorLabel,
  summariseRecordedRules,
} from "@/lib/replay/evidence";

const SCENARIOS = ["spot", "margin", "short", "liquidation"] as const;

async function loadScenario(scenario: string): Promise<{ events: ReplayEvent[]; frames: ReplayFrame[] }> {
  const directory = path.join(process.cwd(), "fixtures/replay/v1", `run-replay-${scenario}`);
  const events: ReplayEvent[] = [];
  const frames: ReplayFrame[] = [];
  let chunkIndex = 0;
  for (;;) {
    const raw: unknown = JSON.parse(await readFile(path.join(directory, `chunk-${chunkIndex}.json`), "utf8"));
    const chunk = ReplayFramesResponseSchema.parse(raw);
    events.push(...chunk.events);
    frames.push(...chunk.frames);
    if (chunk.complete) break;
    chunkIndex += 1;
  }
  return { events, frames };
}

function requiredEvent(events: readonly ReplayEvent[], predicate: (event: ReplayEvent) => boolean): ReplayEvent {
  const event = events.find(predicate);
  if (event === undefined) throw new Error("Synthetic recorded scenario does not contain the required event.");
  return event;
}

describe.each(SCENARIOS)("recorded %s lifecycle evidence", (scenario) => {
  let events: ReplayEvent[];
  let frames: ReplayFrame[];
  beforeAll(async () => { ({ events, frames } = await loadScenario(scenario)); });

  it("is identical to indexing only the reached raw prefix at every recorded close", () => {
    // #given the complete synthetic artifact and its recorded frame boundaries
    const full = buildReplayEvidenceIndex(events);
    // #when each reached lifecycle is compared with an index that cannot see the future
    const mismatches = frames.filter((frame) => {
      const reached = events.filter((event) => event.seq < frame.event_end);
      return !isDeepStrictEqual(reachedTradeLifecycles(full, frame.event_end),
        reachedTradeLifecycles(buildReplayEvidenceIndex(reached), frame.event_end));
    });
    // #then no eventual exit, future PnL or later protection enters an earlier row
    expect(mismatches).toEqual([]);
  });

  it("does not publish a future position or its eventual exit at the signal", () => {
    // #given a recorded entry and its explicit originating signal
    const entry = requiredEvent(events, (event) => event.kind === "entry");
    // #when the prefix ends immediately before the entry fill
    const rows = reachedTradeLifecycles(buildReplayEvidenceIndex(events), entry.seq);
    // #then the not-yet-filled position is absent, even though its ID exists in the full index
    expect(rows.some((row) => row.positionId === entry.position_id)).toBe(false);
  });

  it("has no exit property or future outcomes when only the entry has been reached", () => {
    // #given all outcomes are already present in the source artifact
    const entry = requiredEvent(events, (event) => event.kind === "entry");
    // #when the lifecycle is projected at the fill's exclusive boundary
    const row = reachedTradeLifecycles(buildReplayEvidenceIndex(events), entry.seq + 1)
      .find((value) => value.positionId === entry.position_id);
    // #then source rows survive byte-for-byte without the future outcome object
    expect(row).toEqual({
      positionId: entry.position_id,
      entryEvent: entry,
      events: events.filter((event) => {
        const signal = entry.evidence.signal;
        const seq = typeof signal === "object" && signal !== null && !Array.isArray(signal) ? signal.seq : undefined;
        const pendingSignal = event.evidence.signal;
        return event.seq <= entry.seq && (event === entry || event.seq === seq
          || (event.kind === "pending" && typeof pendingSignal === "object" && pendingSignal !== null
            && !Array.isArray(pendingSignal) && pendingSignal.seq === seq));
      }),
    });
  });

  it("preserves original event evidence rather than reconstructing financial fields", () => {
    // #given original objects from the strict recorded response
    const index = buildReplayEvidenceIndex(events);
    // #when all positions have reached their recorded lifecycle
    const rows = reachedTradeLifecycles(index, (events.at(-1)?.seq ?? -1) + 1);
    // #then every published fact is the exact recorder object, including raw exit evidence
    expect(rows.every((row) => row.events.every((event) => events.includes(event))
      && row.entryEvent === index.eventsById.get(row.entryEvent.id)
      && row.exitEvent === row.events.find((event) => event.kind === "exit" || event.kind === "liquidation"))).toBe(true);
  });
});

describe("explicit evidence links and presentation", () => {
  let events: ReplayEvent[];
  let frames: ReplayFrame[];
  beforeAll(async () => { ({ events, frames } = await loadScenario("spot")); });

  it("links opaque IDs through signal.seq even when timestamps disagree", () => {
    // #given source-bound IDs and deliberately inconsistent synthetic timestamp labels
    const entry = requiredEvent(events, (event) => event.kind === "entry");
    const original = reachedTradeLifecycles(buildReplayEvidenceIndex(events), entry.seq + 1)[0];
    if (original === undefined) throw new Error("Missing first lifecycle.");
    const altered = original.events.map((event, index) => ({ ...event, id: `source-hash/opaque-${index}`, ts: event.ts + index * 4567 }));
    // #when only explicit sequence references can join the facts
    const row = reachedTradeLifecycles(buildReplayEvidenceIndex(altered), entry.seq + 1)[0];
    // #then signal, staged proposal and fill remain in recorded sequence order
    expect(row?.events.map((event) => event.kind)).toEqual(["signal", "pending", "entry"]);
  });

  it("does not attach a signal or pending proposal solely because timestamps match", () => {
    // #given unlinked events at the same pool, side and timestamp as the real signal
    const entry = requiredEvent(events, (event) => event.kind === "entry");
    const real = reachedTradeLifecycles(buildReplayEvidenceIndex(events), entry.seq + 1)[0];
    if (real === undefined) throw new Error("Missing first lifecycle.");
    const unrelated = real.events.filter((event) => event.kind !== "entry").map((event) => ({
      ...event, id: `unlinked/${event.id}`, seq: event.seq + 100_000,
    }));
    const unlinkedEntry = { ...entry, evidence: { ...entry.evidence, signal: null } };
    // #when no signal.seq is recorded on the fill
    const row = reachedTradeLifecycles(buildReplayEvidenceIndex([...unrelated, unlinkedEntry]), 200_000)[0];
    // #then no timestamp inference supplies the absent decision or proposal
    expect(row?.events).toEqual([unlinkedEntry]);
  });

  it("does not follow a malformed forward signal reference", () => {
    // #given an entry that points to an unreached signal sequence
    const entry = requiredEvent(events, (event) => event.kind === "entry");
    const future = { ...requiredEvent(events, (event) => event.kind === "signal"), id: "future-source", seq: entry.seq + 50 };
    const invalid = { ...entry, evidence: { ...entry.evidence, signal: { seq: future.seq } } };
    // #when the cursor has only reached the entry
    const row = reachedTradeLifecycles(buildReplayEvidenceIndex([invalid, future]), entry.seq + 1)[0];
    // #then future evidence is not traversed
    expect(row?.events).toEqual([invalid]);
  });

  it("keeps position IDs stable across a future exit", () => {
    // #given the first recorded trade and all later events
    const entry = requiredEvent(events, (event) => event.kind === "entry");
    const index = buildReplayEvidenceIndex(events);
    // #when the cursor advances beyond the trade's exit
    const atEntry = reachedTradeLifecycles(index, entry.seq + 1)[0]?.positionId;
    const atEnd = reachedTradeLifecycles(index, (events.at(-1)?.seq ?? 0) + 1)[0]?.positionId;
    // #then neither row index nor exit ID replaces its identity
    expect(atEnd).toBe(atEntry);
  });

  it("rejects duplicate source identities rather than silently overwriting evidence", () => {
    // #given a duplicated recorded event
    const event = requiredEvent(events, () => true);
    // #when indexing the ambiguous source
    // #then the index fails explicitly
    expect(() => buildReplayEvidenceIndex([event, { ...event }])).toThrow("duplicate");
  });

  it("returns no lifecycle for an empty or invalid reached boundary", () => {
    // #given a complete artifact and a cursor without a reached event
    const index = buildReplayEvidenceIndex(events);
    // #when no valid exclusive prefix exists
    // #then nothing from the completed run is exposed
    expect([0, -1, Number.NaN, Infinity].map((end) => reachedTradeLifecycles(index, end))).toEqual([[], [], [], []]);
  });

  it("summarises recorded current and previous values with full indicator names", () => {
    // #given a true recorder rule, not a chart-derived crossover
    const event = requiredEvent(events, (value) => value.kind === "signal" && value.evidence.status === "true");
    // #when structured evidence is summarised
    const rules = summariseRecordedRules(event);
    // #then the actual operands, values, periods and evaluation state are preserved
    expect(rules).toEqual([{
      path: "entry", operator: "crosses above", status: "true", reason: null, lag: 0,
      operands: [
        { phase: "current", role: "left", label: "Close · 15m", status: "defined", value: 1.92522364 },
        { phase: "current", role: "right", label: "Simple moving average (period 20) · 15m", status: "defined", value: 1.9230522165000004 },
        { phase: "previous", role: "left", label: "Close · 15m", status: "defined", value: 1.91095337 },
        { phase: "previous", role: "right", label: "Simple moving average (period 20) · 15m", status: "defined", value: 1.9279540445000005 },
      ],
    }]);
  });

  it("preserves false, undefined and not-evaluated rule states without inventing a hold reason", () => {
    // #given the recorded warm-up, failed comparison and absent-position branches
    const statuses = ["false", "undefined", "notEvaluated"];
    // #when summarising each recorded branch
    const summaries = statuses.map((status) => {
      const event = requiredEvent(events, (value) => value.kind === "signal" && value.evidence.status === status);
      return [summariseRecordedRules(event)[0]?.status, recordedDecisionReason(event)];
    });
    // #then an absent reason stays absent rather than becoming a financial explanation
    expect(summaries).toEqual([
      ["false", "Decision reason unavailable"],
      ["undefined", "Decision reason unavailable"],
      ["notEvaluated", "there is no open position"],
    ]);
  });

  it("never coerces missing evidence into false or a zero operand", () => {
    // #given an event with no structured recorder evidence
    const event = { ...requiredEvent(events, () => true), evidence: {} };
    // #when projecting optional evidence
    // #then unavailable facts remain distinct from a failed rule or zero value
    expect({ rules: summariseRecordedRules(event), status: recordedRuleStatus(undefined), reason: recordedDecisionReason(event) })
      .toEqual({ rules: [], status: "unavailable", reason: "Decision reason unavailable" });
  });

  it("uses named parameters for recorded strategy inputs without chart-only claims", () => {
    // #given a recorder indicator with a component and non-default parameters
    const sample = frames.flatMap((frame) => frame.indicator_values)[0];
    if (sample === undefined) throw new Error("Missing indicator sample.");
    // #when rendering a human-readable name
    const label = replayIndicatorLabel({ ...sample, name: "macd", parameters: { fast: 12, slow: 26, signal: 9 }, component: "histogram", tf: "1h" });
    // #then abbreviations and raw JSON are not required to understand the inputs
    expect(label).toBe("Moving average convergence divergence (fast period 12, slow period 26, signal period 9) · 1h · Histogram");
  });

  it("keeps every raw evidence disclosure closed on first render", () => {
    // #given a reached signal and contemporaneous inputs
    const event = requiredEvent(events, (value) => value.kind === "signal" && value.evidence.status === "true");
    // #when the panel is rendered before user interaction
    const html = renderToStaticMarkup(createElement(DecisionPanel, { event, indicators: [] }));
    // #then JSON and cursor samples are opt-in native disclosures
    const disclosures = ["Recorded evidence and raw JSON", "Strategy indicator values at the cursor"];
    const openingTags = disclosures.map((label) => {
      const summary = html.indexOf(label);
      const start = html.lastIndexOf("<details", summary);
      return html.slice(start, html.indexOf(">", start) + 1);
    });
    expect(openingTags.map((tag) => tag.startsWith("<details") && !/\sopen(?:\s|=|>)/.test(tag))).toEqual([true, true]);
  });

  it("renders only reached lifecycle stages and never a venue submission or eventual PnL", () => {
    // #given a position whose eventual outcome exists in the complete artifact
    const entry = requiredEvent(events, (event) => event.kind === "entry");
    const related = reachedTradeLifecycles(buildReplayEvidenceIndex(events), entry.seq + 1)[0]?.events ?? [];
    // #when the selected trade has reached only its fill
    const html = renderToStaticMarkup(createElement(TradeLifecycle, { events: related, selectedId: entry.id, onSelect: () => undefined }));
    // #then no unreached exit or invented exchange lifecycle appears
    expect({ signal: html.includes("Signal recorded"), pending: html.includes("Proposal staged"), filled: html.includes("Entry filled"), outcome: /Net PnL|Exit filled|venue submitted|Order submitted/.test(html) })
      .toEqual({ signal: true, pending: true, filled: true, outcome: false });
  });

  it("separates initial protection, effective protection, size and financing in an open position", () => {
    // #given the first contemporaneous recorded open position
    const frame = frames.find((value) => value.positions.length > 0);
    if (frame === undefined) throw new Error("Missing open position frame.");
    // #when rendering the cursor position without reading its later trade
    const html = renderToStaticMarkup(createElement(PositionPanel, { positions: frame.positions, leverage: 1, timestamp: frame.close_ts }));
    // #then every label identifies its financial meaning and no eventual outcome appears
    expect(["Initial stop loss", "Effective stop", "Trailing stop", "Entry notional", "Marked notional", "Size (base units)", "Borrow paid", "Time held", "Mark-to-stop exposure"].every((label) => html.includes(label))).toBe(true);
  });
});
