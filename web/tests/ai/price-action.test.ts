import { describe, expect, it } from "vitest";

import hypothesis from "../../../docs/knowledge-base/price-action/resistance-breakout-strategy.json";
import { builderFromStrategy, parseStrategyJSON, validateStrategy } from "@/lib/ai/strategy";
import { DEFAULT_BUILDER, strategyFromBuilder } from "@/lib/strategy-builder";

describe("price action strategy workflow", () => {
  it("imports the exact versioned hypothesis without inventing detector parameters", () => {
    // #given / #when
    const strategy = parseStrategyJSON(JSON.stringify(hypothesis));
    // #then
    expect(strategy.entry.left).toMatchObject({ ind: "pa_resistance_breakout_v1", tf: "1h" });
  });
  it("round-trips the signal through the visual builder without a fake period", () => {
    // #given
    const strategy = validateStrategy(hypothesis);
    // #when
    const builder = builderFromStrategy(strategy, DEFAULT_BUILDER);
    const result = strategyFromBuilder(builder);
    // #then
    expect(result.entry.all?.[0]).toEqual({ left: { ind: "pa_resistance_breakout_v1", tf: "1h" }, op: ">", right: 0.5, lag: 0 });
  });
  it("rejects a coarser price-action operand before sending the run", () => {
    // #given
    const document = structuredClone(hypothesis);
    document.entry.left.tf = "4h";
    // #when / #then
    expect(() => validateStrategy(document)).toThrow("native 1h execution timeframe");
  });
  it("rejects disguised period configuration for the fixed-v1 detector", () => {
    // #given
    const document = { ...hypothesis, entry: { ...hypothesis.entry, left: { ...hypothesis.entry.left, period: 20 } } };
    // #when / #then
    expect(() => validateStrategy(document)).toThrow("does not support parameter period");
  });
});
