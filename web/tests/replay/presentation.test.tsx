import { readFileSync } from "node:fs";
import path from "node:path";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { ReplayContext } from "@/components/replay/replay-context";
import { DecisionPanel } from "@/components/replay/decision-panel";
import { ReplayDescriptorSchema, ReplayFramesResponseSchema, type ReplayData, type ReplayFrame } from "@/lib/contract/replay";
import { buildReplayEvidenceIndex, reachedTradeLifecycles } from "@/lib/replay/evidence";
import { formatSignedUsd } from "@/lib/format";

const root = path.resolve("fixtures/replay/v1/run-replay-spot");
const descriptor = ReplayDescriptorSchema.parse(JSON.parse(readFileSync(path.join(root, "descriptor.json"), "utf8")));
const pages = descriptor.chunks.map((chunk) => ReplayFramesResponseSchema.parse(JSON.parse(readFileSync(path.join(root, `chunk-${chunk.index}.json`), "utf8"))));
const data: ReplayData = { descriptor, frames: pages.flatMap((page) => page.frames), events: pages.flatMap((page) => page.events) };
const index = buildReplayEvidenceIndex(data.events);
function context(frame: ReplayFrame): string {
  const trades = reachedTradeLifecycles(index, frame.event_end);
  return renderToStaticMarkup(createElement(ReplayContext, {
    data, frame, indicators: frame.indicator_values, event: data.events[frame.event_start] ?? null,
    ruleEvent: null, trade: trades.at(-1), selectedId: null,
    selectedPositionId: trades.at(-1)?.positionId ?? null, onSelect: () => undefined, onPosition: () => undefined,
  }));
}

describe("reference composition remains recorded-evidence driven", () => {
  it("shows the flat-account state before any entry without revealing later outcomes", () => {
    // #given the first recorded close with the complete artifact available
    const frame = data.frames[0];
    if (frame === undefined) throw new Error("Synthetic replay frame missing");
    // #when the context rail renders that close
    const html = context(frame);
    // #then no later trade is presented as a current fact
    expect({ flat: html.includes("No open position"), futureOutcome: html.includes("Last trade"), fabricatedMargin: html.includes("Isolated") })
      .toEqual({ flat: true, futureOutcome: false, fabricatedMargin: false });
  });

  it("renders the exact reached exit PnL rather than the comp's example profit", () => {
    // #given a real engine-generated exit, not the reference image's figures
    const exit = data.events.find((event) => event.kind === "exit");
    const frame = exit === undefined ? undefined : data.frames[exit.frame_index];
    if (exit === undefined || frame === undefined || exit.pnl_usd === null) throw new Error("Synthetic exit missing");
    // #when the recorded exit becomes known
    const html = context(frame);
    // #then its real net amount is shown and the reference's invented value is absent
    expect({ actual: html.includes(formatSignedUsd(exit.pnl_usd)), reference: html.includes("+$80.16") })
      .toEqual({ actual: true, reference: false });
  });

  it("restores the earlier flat context exactly after viewing later evidence", () => {
    // #given a prior render and a completed-replay context render
    const first = data.frames[0];
    const final = data.frames.at(-1);
    if (first === undefined || final === undefined) throw new Error("Synthetic history missing");
    const before = context(first);
    context(final);
    // #when the historical cursor returns to the beginning
    const restored = context(first);
    // #then the rendered facts are identical
    expect(restored).toBe(before);
  });

  it("keeps raw JSON and operands collapsed while retaining readable rule summaries", () => {
    // #given a reached strategy signal
    const event = data.events.find((item) => item.kind === "signal" && item.evidence.status === "true");
    if (event === undefined) throw new Error("Synthetic signal missing");
    // #when compact decision evidence is rendered
    const html = renderToStaticMarkup(createElement(DecisionPanel, { event, indicators: [], showIndicators: false }));
    // #then only the outer evidence panel opens automatically
    expect({ openPanels: (html.match(/<details open=""/g) ?? []).length, raw: html.includes("Recorded evidence and raw JSON"), rule: html.includes("crosses above") })
      .toEqual({ openPanels: 1, raw: true, rule: true });
  });
});
