import { describe, expect, it } from "vitest";
import { BuilderSchema, DEFAULT_BUILDER, builderErrors, explainRules, initialIndicatorParams, strategyFromBuilder } from "@/lib/strategy-builder";
import { IndicatorCatalogueSchema } from "@/lib/contract/indicators";
import indicatorFixture from "@/fixtures/indicators.json";

describe("visual strategy builder", () => {
  it("initialises required MACD parameters when registry defaults are absent", () => {
    // #given
    const spec = IndicatorCatalogueSchema.parse(indicatorFixture).indicators.find((item) => item.name === "macd")!;
    // #when
    const params = initialIndicatorParams(spec);
    // #then
    expect(params).toEqual({ fast: 12, slow: 26, signal: 9 });
  });
  it.each([2.01, 5])("rejects risk %s above the profile's 2 percent heat ceiling", (riskPct) => {
    // #given
    const state = { ...DEFAULT_BUILDER, risk_pct: riskPct };
    // #when
    const issues = builderErrors(state);
    // #then
    expect(issues.join(" ")).toContain("risk_pct");
  });

  it("accepts risk at the profile's heat ceiling", () => {
    // #given
    const state = { ...DEFAULT_BUILDER, risk_pct: 2 };
    // #when
    const issues = builderErrors(state);
    // #then
    expect(issues).toEqual([]);
  });
  it("uses one execution timeframe for rules and ATR stops", () => {
    // #given
    const state = { ...DEFAULT_BUILDER, timeframe: "4h" as const };
    // #when
    const strategy = strategyFromBuilder(state);
    // #then
    expect([strategy.baseTimeframe, strategy.entry.all?.[0]?.left, strategy.stops.stopLoss]).toEqual([
      "4h", { price: "close" }, { type: "atr", tf: "4h", period: 14, mult: 2 },
    ]);
  });

  it("round-trips selected pool, indicator settings and rule order", () => {
    // #given
    const state = { ...DEFAULT_BUILDER, pool_id: "specific-pool", months: 12 as const,
      indicators: DEFAULT_BUILDER.indicators.map((study) => ({ ...study, period: 21 })),
      entry: [...DEFAULT_BUILDER.entry, { id: "rsi-filter", left: "rsi-1", op: ">" as const, right: "number", value: 30, enabled: true }],
    };
    // #when
    const restored = BuilderSchema.parse(JSON.parse(JSON.stringify(state)));
    // #then
    expect(restored).toEqual(state);
  });

  it("disabled conditions do not reach the authoritative rule document", () => {
    // #given
    const state = { ...DEFAULT_BUILDER, entry: [...DEFAULT_BUILDER.entry,
      { id: "disabled", left: "missing-indicator", op: ">" as const, right: "number", value: 0, enabled: false }],
    };
    // #when
    const rules = strategyFromBuilder(state).entry.all;
    // #then
    expect(rules).toHaveLength(1);
  });

  it("refuses a removed indicator referenced by enabled conditions", () => {
    // #given
    const state = { ...DEFAULT_BUILDER, indicators: DEFAULT_BUILDER.indicators.filter((study) => study.id !== "ema-1") };
    // #when
    const issues = builderErrors(state);
    // #then
    expect(issues[0]).toContain("removed indicator");
  });

  it("generates explanations from the actual edited threshold", () => {
    // #given
    const state = { ...DEFAULT_BUILDER, exit: DEFAULT_BUILDER.exit.map((rule) => ({ ...rule, value: 81 })) };
    // #when
    const explanation = explainRules(state.exit, state);
    // #then
    expect(explanation).toContain("81");
  });

  it("passes multi-output parameters and component without a second formula", () => {
    // #given
    const state = { ...DEFAULT_BUILDER,
      indicators: [...DEFAULT_BUILDER.indicators, { id: "macd", ind: "macd", period: 14,
        params: { fast: 8, slow: 21, signal: 5 }, component: "histogram", visible: true, oversold: 30, overbought: 70 }],
      entry: [{ id: "macd-rule", left: "macd", op: ">" as const, right: "number", value: 0, enabled: true }],
    };
    // #when
    const left = strategyFromBuilder(state).entry.all?.[0]?.left;
    // #then
    expect(left).toMatchObject({ ind: "macd", fast: 8, slow: 21, signal: 5, component: "histogram" });
  });

  it("rejects invalid capital rather than silently resetting it", () => {
    // #given
    const state = { ...DEFAULT_BUILDER, initial_capital: -1 };
    // #when
    const issues = builderErrors(state);
    // #then
    expect(issues.join(" ")).toContain("initial_capital");
  });
});
