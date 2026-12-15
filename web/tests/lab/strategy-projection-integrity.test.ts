import { describe, expect, it } from "vitest";

import { ENGINE_CATALOGUE, parseStrategyJSON } from "@/lib/ai/strategy";
import { DEFAULT_BUILDER } from "@/lib/strategy-builder";
import { createStrategyEditor, strategyEditorReducer, type StrategyEditorState } from "@/lib/strategy-editor";
import { SavedEditorMetadataSchema, savedResearchConfig } from "@/lib/strategy-projection";

import hybrid from "../../../fixtures/strategies/hybrid-trend-momentum-v2.json";

function initial(document: unknown = hybrid): StrategyEditorState {
  return strategyEditorReducer(createStrategyEditor(DEFAULT_BUILDER), { type: "apply-json", text: JSON.stringify(document), catalogue: ENGINE_CATALOGUE });
}

describe("projection integrity review regressions", () => {
  it("recognises preserved research settings beyond the visual risk limit without changing canonical rules", () => {
    // #given
    const imported = initial({ ...hybrid, sizing: { type: "riskPct", pct: 3 } });
    const before = JSON.stringify(imported.document);
    // #when
    const config = savedResearchConfig({ ...imported.config, preserves_document: true }, imported.document!, ENGINE_CATALOGUE);
    // #then
    expect({ risk: config?.risk_pct, unchanged: JSON.stringify(imported.document) === before }).toEqual({ risk: 3, unchanged: true });
  });

  it("derives study identities from canonical rules rather than trusting saved visual rows", () => {
    // #given
    const imported = initial();
    // #when
    const config = savedResearchConfig({ ...imported.config, indicators: [], preserves_document: true }, imported.document!, ENGINE_CATALOGUE);
    // #then
    expect(config?.indicators.map(({ ind, period }) => [ind, period])).toEqual(imported.config.indicators.map(({ ind, period }) => [ind, period]));
  });

  it("refuses malformed run metadata rather than substituting execution assumptions", () => {
    // #given / #when / #then
    expect(savedResearchConfig({ ...DEFAULT_BUILDER, preserves_document: true, initial_capital: -1 }, parseStrategyJSON(JSON.stringify(hybrid)), ENGINE_CATALOGUE)).toBeNull();
  });

  it("retains all canonical studies when a saved projection exceeds the visual study cap", () => {
    // #given
    const imported = initial({ ...hybrid, entry: { any: Array.from({ length: 13 }, (_, index) => ({
      left: { ind: "ema", tf: "15m", period: index + 2 }, op: ">", right: 1,
    })) } });
    // #when
    const config = savedResearchConfig({ ...imported.config, preserves_document: true }, imported.document!, ENGINE_CATALOGUE);
    // #then
    expect(config?.indicators.filter(study => study.ind === "ema").length).toBeGreaterThanOrEqual(13);
  });
  it("locks and rejects shared trailing when the imported document has no stop distance", () => {
    // #given
    const imported = initial({ ...hybrid, sizing: { type: "fixedUsd", usd: 100 },
      stops: { stopLoss: null, takeProfit: null, trailing: null, maxHoldBars: 96 } });
    // #when
    const next = strategyEditorReducer(imported, { type: "edit", patch: { trailing: true } });
    // #then
    expect({ readOnly: imported.readOnlyFields.includes("trailing"), unchanged: next.document === imported.document,
      error: !!next.visualError }).toEqual({ readOnly: true, unchanged: true, error: true });
  });
  it("realigns native study identities before a subsequent RSI parameter edit", () => {
    // #given
    const imported = initial();
    // #when
    const aligned = strategyEditorReducer(imported, { type: "edit", patch: { timeframe: "1h" } });
    const next = strategyEditorReducer(aligned, { type: "edit", patch: (current) => ({ indicators: current.indicators.map((study) => study.ind === "rsi"
      ? { ...study, period: 21, params: { ...study.params, period: 21 } } : study) }) });
    // #then
    expect({ error: next.visualError, frames: [...new Set(next.config.indicators.map((study) => study.tf))],
      execution: next.document?.baseTimeframe, entry: next.document?.entry.all?.[3]?.left,
      exit: next.document?.exit?.any?.[0]?.all?.[0]?.left, stop: next.document?.stops.stopLoss,
    }).toEqual({ error: null, frames: ["1h"], execution: "1h", entry: { ind: "rsi", tf: "1h", period: 21 },
      exit: { ind: "rsi", tf: "1h", period: 21 }, stop: { type: "atr", tf: "1h", period: 14, mult: 2 } });
  });

  it("refuses an EMA identity collision instead of silently transferring reference ownership", () => {
    // #given
    const imported = initial();
    const ema20 = imported.config.indicators.find((study) => study.ind === "ema" && study.period === 20)!;
    // #when
    const next = strategyEditorReducer(imported, { type: "edit", patch: (current) => ({ indicators: current.indicators.map((study) => study.id === ema20.id
      ? { ...study, period: 50, params: { ...study.params, period: 50 } } : study) }) });
    // #then
    expect({ unchanged: next.document === imported.document, error: next.visualError?.includes("match another study") })
      .toEqual({ unchanged: true, error: true });
  });

  it("refuses output collisions between stochastic K and D", () => {
    // #given
    const imported = initial();
    // #when
    const next = strategyEditorReducer(imported, { type: "edit", patch: (current) => ({ indicators: current.indicators.map((study) => study.ind === "stoch" && study.component === "k"
      ? { ...study, component: "d" } : study) }) });
    // #then
    expect({ unchanged: next.document === imported.document, error: next.visualError?.includes("match another study") })
      .toEqual({ unchanged: true, error: true });
  });

  it("extracts safe metadata from a full saved projection outside the visual risk limit", () => {
    // #given
    const imported = initial({ ...hybrid, sizing: { type: "riskPct", pct: 3 } });
    const payload = { ...imported.config, preserves_document: true };
    // #when
    const parsed = SavedEditorMetadataSchema.parse(payload);
    const reloaded = strategyEditorReducer(createStrategyEditor(DEFAULT_BUILDER), {
      type: "load", config: { ...DEFAULT_BUILDER, ...parsed }, document: imported.document!, catalogue: ENGINE_CATALOGUE,
    });
    // #then
    expect({ document: reloaded.document, risk: reloaded.config.risk_pct, warning: reloaded.warnings.some((warning) => warning.startsWith("sizing:")) })
      .toEqual({ document: parseStrategyJSON(JSON.stringify({ ...hybrid, sizing: { type: "riskPct", pct: 3 } })), risk: 3, warning: true });
  });

  it("updates a shared ATR period without overwriting independent target and trailing multipliers", () => {
    // #given
    const imported = initial({ ...hybrid, stops: { ...hybrid.stops,
      trailing: { type: "atr", tf: "15m", period: 14, mult: 4 },
      takeProfit: { type: "atr", tf: "15m", period: 7, mult: 5 } } });
    const atr = imported.config.indicators.find((study) => study.ind === "atr" && study.period === 14)!;
    // #when
    const next = strategyEditorReducer(imported, { type: "edit", patch: (current) => ({ indicators: current.indicators.map((study) => study.id === atr.id
      ? { ...study, period: 21, params: { ...study.params, period: 21 } } : study) }) });
    // #then
    expect({ stops: next.document?.stops, error: next.visualError }).toEqual({ error: null, stops: {
      stopLoss: { type: "atr", tf: "15m", period: 21, mult: 2 },
      trailing: { type: "atr", tf: "15m", period: 21, mult: 4 },
      takeProfit: { type: "atr", tf: "15m", period: 7, mult: 5 }, maxHoldBars: 96 } });
  });
});
