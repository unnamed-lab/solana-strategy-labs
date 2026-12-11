import { describe, expect, it } from "vitest";

import { contextJSON, specificationPrompt } from "@/lib/ai/prompts";
import { builderFromStrategy, compareStrategies, ENGINE_CATALOGUE, exportStrategy, parseAssistantDraft, parseStrategyJSON, validateStrategy } from "@/lib/ai/strategy";
import { DEFAULT_BUILDER, strategyFromBuilder } from "@/lib/strategy-builder";

describe("canonical AI strategy boundary", () => {
  it("round-trips the real builder through JSON without changing rules", () => {
    // #given
    const original = strategyFromBuilder(DEFAULT_BUILDER);
    // #when
    const rebuilt = strategyFromBuilder(builderFromStrategy(parseStrategyJSON(exportStrategy(original)), DEFAULT_BUILDER));
    // #then
    expect(rebuilt).toEqual(original);
  });
  it("preserves flat ANY logic and rule order in the visual editor", () => {
    // #given
    const original = strategyFromBuilder({ ...DEFAULT_BUILDER, entry_logic: "any" });
    // #when
    const rebuilt = strategyFromBuilder(builderFromStrategy(original, DEFAULT_BUILDER));
    // #then
    expect(rebuilt.entry).toEqual(original.entry);
  });
  it.each(["unknown_indicator", "eval"]) ("rejects unsupported indicator %s", (ind) => {
    // #given
    const draft = strategyFromBuilder(DEFAULT_BUILDER);
    draft.entry = { left: { ind, period: 14 }, op: ">", right: 2 };
    // #when / #then
    expect(() => validateStrategy(draft)).toThrow("Unsupported indicator");
  });
  it("checks registry bounds rather than just generic parameter types", () => {
    // #given
    const draft = strategyFromBuilder(DEFAULT_BUILDER);
    draft.entry = { left: { ind: "bbands", period: 14, deviations: 0.01, component: "upper" }, op: ">", right: 2 };
    // #when / #then
    expect(() => validateStrategy(draft)).toThrow("bbands.deviations");
  });
  it.each(["{", JSON.stringify({ ...strategyFromBuilder(DEFAULT_BUILDER), script: "alert(1)" }), " ".repeat(32769)])("refuses malformed, executable-field or oversized import %#", (text) => {
    // #given / #when / #then
    expect(() => parseStrategyJSON(text)).toThrow();
  });
  it("refuses engine-valid nested logic without changing its meaning", () => {
    // #given
    const draft = strategyFromBuilder(DEFAULT_BUILDER);
    draft.entry = { not: draft.entry };
    // #when / #then
    expect(() => builderFromStrategy(draft, DEFAULT_BUILDER)).toThrow("No rules were dropped");
  });
  it("accepts exactly one fenced JSON document", () => {
    // #given
    const draft = strategyFromBuilder(DEFAULT_BUILDER);
    // #when
    const parsed = parseAssistantDraft(`\`\`\`json\n${exportStrategy(draft)}\n\`\`\``);
    // #then
    expect(parsed).toEqual(draft);
  });
  it("does not extract an arbitrary brace block from prose", () => {
    // #given / #when / #then
    expect(() => parseAssistantDraft(`Here is it: ${exportStrategy(strategyFromBuilder(DEFAULT_BUILDER))}`)).toThrow("Invalid JSON");
  });
  it("lists changed parameters and conditions without mutating either input", () => {
    // #given
    const before = strategyFromBuilder(DEFAULT_BUILDER);
    const after = { ...before, sizing: { type: "riskPct" as const, pct: 1 } };
    // #when
    const delta = compareStrategies(before, after);
    // #then
    expect(delta).toEqual([{ path: "sizing.pct", before: "0.25", after: "1" }]);
  });
  it("publishes the engine registry and an external copy prompt from one artefact", () => {
    // #given
    const prompt = specificationPrompt("generate");
    // #when / #then
    expect(ENGINE_CATALOGUE.every((spec) => prompt.includes(spec.name))).toBe(true);
  });
  it("does not include unrelated top-level app data in explicit context", () => {
    // #given
    const context = { page: "settings" as const, helpTopic: "CORS", apiKey: "test-key" };
    // #when / #then
    expect(contextJSON(context)).not.toContain("test-key");
  });
});
