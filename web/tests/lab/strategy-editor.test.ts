import { describe, expect, it } from "vitest";

import { ENGINE_CATALOGUE, exportStrategy, parseStrategyJSON, sameStrategyMeaning } from "@/lib/ai/strategy";
import { DEFAULT_BUILDER, strategyFromBuilder, type BuilderConfig } from "@/lib/strategy-builder";
import { createStrategyEditor, strategyEditorReducer, type StrategyEditorState } from "@/lib/strategy-editor";

function apply(state: StrategyEditorState, text: string): StrategyEditorState {
  return strategyEditorReducer(strategyEditorReducer(state, { type: "json-draft", text }), { type: "apply-json", text, catalogue: ENGINE_CATALOGUE });
}

const changed: BuilderConfig = { ...DEFAULT_BUILDER, name: "Test input: RSI 21 with shorts", version: "2.1.0", timeframe: "4h", direction: "both",
  indicators: DEFAULT_BUILDER.indicators.map((item) => ({ ...item, period: item.ind === "ema" ? 55 : 21 })),
  entry: [{ id: "rsi-test", left: "rsi-1", op: "crossesAbove", right: "number", value: 40, enabled: true }], entry_logic: "any",
  risk_pct: 0.5, stop_type: "percent", stop_percent: 4, target_r: 3, trailing: true, max_hold: 48 };

describe("strategy editor canonical transitions", () => {
  it("atomically replaces all rule settings on a valid import while retaining explicit run settings", () => {
    // #given
    const initial = createStrategyEditor({ ...DEFAULT_BUILDER, pool_id: "test-pool", description: "Local metadata", fee_bps: 42 });
    // #when
    const next = apply(initial, exportStrategy(strategyFromBuilder(changed)));
    // #then
    expect({ document: strategyFromBuilder(next.config), pool: next.config.pool_id, description: next.config.description, fee: next.config.fee_bps,
      draft: next.jsonDraft, error: next.importError, success: next.importNotice?.startsWith("JSON applied") }).toEqual({
      document: strategyFromBuilder(changed), pool: "test-pool", description: "Local metadata", fee: 42, draft: null, error: null, success: true });
  });

  it("a second import removes the first import's short rules, indicators and trailing setting", () => {
    // #given
    const first = apply(createStrategyEditor(DEFAULT_BUILDER), exportStrategy(strategyFromBuilder(changed)));
    // #when
    const next = apply(first, exportStrategy(strategyFromBuilder(DEFAULT_BUILDER)));
    // #then
    expect({ document: strategyFromBuilder(next.config), short: next.config.short_entry, names: next.config.indicators.map((item) => item.ind) })
      .toEqual({ document: strategyFromBuilder(DEFAULT_BUILDER), short: [], names: ["ema", "rsi", "atr"] });
  });

  it.each(["", "{", JSON.stringify({ schema: "strategy/v2" }), JSON.stringify({ ...strategyFromBuilder(DEFAULT_BUILDER), extra: true }),
    JSON.stringify({ ...strategyFromBuilder(DEFAULT_BUILDER), entry: { all: [] } })])("refuses invalid draft %# without partial application or history mutation", (text) => {
    // #given
    const initial = createStrategyEditor(changed);
    // #when
    const next = apply(initial, text);
    // #then
    expect({ config: next.config === initial.config, history: next.history, draft: next.jsonDraft, error: !!next.importError, notice: next.importNotice })
      .toEqual({ config: true, history: [], draft: text, error: true, notice: null });
  });

  it.each(["nested", "between", "coarser", "optional", "sizing", "timeframe", "risk ceiling"])("preserves engine-valid but partially editable %s JSON without calling it invalid", (feature) => {
    // #given
    const doc = strategyFromBuilder(DEFAULT_BUILDER);
    if (feature === "nested") doc.entry = { all: [{ any: [doc.entry, doc.entry] }, doc.entry] };
    if (feature === "between") doc.entry = { left: { price: "close" }, op: "between", right: 1, upper: 5 };
    if (feature === "coarser") doc.entry = { left: { ind: "rsi", period: 21, tf: "4h" }, op: ">", right: 30 };
    if (feature === "optional") delete doc.exit;
    if (feature === "sizing") doc.sizing = { type: "fixedUsd", usd: 100 };
    if (feature === "timeframe") doc.baseTimeframe = "5m";
    if (feature === "risk ceiling") doc.sizing = { type: "riskPct", pct: 3 };
    const text = exportStrategy(doc);
    const initial = createStrategyEditor(DEFAULT_BUILDER);
    // #when
    const next = apply(initial, text);
    // #then
    expect({ document: next.document, draft: next.jsonDraft, error: next.importError, partial: next.warnings.length > 0 })
      .toEqual({ document: parseStrategyJSON(text), draft: null, error: null, partial: true });
  });

  it("keeps incomplete draft text intact during unrelated visual edits", () => {
    // #given
    const initial = strategyEditorReducer(createStrategyEditor(DEFAULT_BUILDER), { type: "json-draft", text: '{"name":' });
    // #when
    const next = strategyEditorReducer(initial, { type: "edit", patch: { risk_pct: 0.5 } });
    // #then
    expect([next.jsonDraft, next.config.risk_pct]).toEqual(['{"name":', 0.5]);
  });

  it("keeps an invalid draft's error visible during unrelated visual edits", () => {
    // #given
    const initial = apply(createStrategyEditor(DEFAULT_BUILDER), "{invalid");
    // #when
    const next = strategyEditorReducer(initial, { type: "edit", patch: { risk_pct: 0.5 } });
    // #then
    expect([next.jsonDraft, next.importError]).toEqual(["{invalid", initial.importError]);
  });

  it("does not destroy draft text on undo", () => {
    // #given
    const initial = strategyEditorReducer(createStrategyEditor(DEFAULT_BUILDER), { type: "json-draft", text: "{" });
    // #when / #then
    expect(strategyEditorReducer(initial, { type: "undo" })).toBe(initial);
  });

  it("discards text without resetting the visual strategy", () => {
    // #given
    const initial = strategyEditorReducer(createStrategyEditor(changed), { type: "json-draft", text: "{" });
    // #when
    const next = strategyEditorReducer(initial, { type: "discard-json" });
    // #then
    expect([next.config, next.jsonDraft, next.importError]).toEqual([changed, null, null]);
  });

  it("undoes and redoes ordinary edits rather than discarding edits since the last import", () => {
    // #given
    const first = apply(createStrategyEditor(DEFAULT_BUILDER), exportStrategy(strategyFromBuilder(changed)));
    const edited = strategyEditorReducer(first, { type: "edit", patch: { name: "Manual edit" } });
    // #when
    const undone = strategyEditorReducer(edited, { type: "undo" });
    const redone = strategyEditorReducer(undone, { type: "redo" });
    // #then
    expect([undone.config.name, redone.config.name]).toEqual([changed.name, "Manual edit"]);
  });

  it("applies rapid nested edits to the latest state immutably", () => {
    // #given
    const initial = createStrategyEditor(DEFAULT_BUILDER);
    // #when
    const first = strategyEditorReducer(initial, { type: "edit", patch: (current) => ({ indicators: current.indicators.map((item) => ({ ...item, period: 21 })) }) });
    const second = strategyEditorReducer(first, { type: "edit", patch: (current) => ({ indicators: current.indicators.map((item) => ({ ...item, visible: false })) }) });
    // #then
    expect([second.config.indicators.map((item) => [item.period, item.visible]), initial.config.indicators[0]?.period])
      .toEqual([[[21, false], [21, false], [21, false]], 20]);
  });

  it("normalises schema defaults and indicator defaults without changing meaning", () => {
    // #given
    const doc = strategyFromBuilder(DEFAULT_BUILDER);
    doc.entry = { left: { ind: "bbands", period: 20, component: "upper" }, op: ">", right: 30 };
    const { schema: _schema, version: _version, ...withoutDefaults } = doc;
    // #when
    const parsed = parseStrategyJSON(JSON.stringify(withoutDefaults));
    const next = apply(createStrategyEditor(DEFAULT_BUILDER), JSON.stringify(withoutDefaults));
    // #then
    expect(sameStrategyMeaning(parsed, strategyFromBuilder(next.config))).toBe(true);
  });

  it("compares stop meaning independently of JSON key order", () => {
    // #given
    const doc = strategyFromBuilder(DEFAULT_BUILDER);
    doc.stops.trailing = { mult: 2, period: 14, tf: "1h", type: "atr" };
    // #when
    const next = apply(createStrategyEditor(DEFAULT_BUILDER), JSON.stringify(doc));
    // #then
    expect(next.importError).toBeNull();
  });

  it("loads a saved configuration without keeping transient drafts or history", () => {
    // #given
    const initial = apply(createStrategyEditor(DEFAULT_BUILDER), "{");
    // #when
    const next = strategyEditorReducer(initial, { type: "load", config: changed });
    // #then
    expect(next).toEqual(createStrategyEditor(changed));
  });

  it("uses the supplied engine registry consistently for import, export and assistant review", async () => {
    // #given a test registry with a name not in the static artefact
    const { parseAssistantDraft } = await import("@/lib/ai/strategy");
    const spec = ENGINE_CATALOGUE.find((item) => item.name === "rsi")!;
    const catalogue = [...ENGINE_CATALOGUE, { ...spec, name: "test_registry_rsi" }];
    const doc = strategyFromBuilder(DEFAULT_BUILDER);
    doc.entry = { left: { ind: "test_registry_rsi", period: 21 }, op: ">", right: 40 };
    // #when
    const text = exportStrategy(doc, catalogue);
    const parsed = parseAssistantDraft(text, catalogue);
    const initial = strategyEditorReducer(createStrategyEditor(DEFAULT_BUILDER), { type: "json-draft", text });
    const next = strategyEditorReducer(initial, { type: "apply-json", text, catalogue });
    // #then
    expect({ parsed: parsed.name, error: next.importError, study: next.config.indicators[0]?.ind })
      .toEqual({ parsed: DEFAULT_BUILDER.name, error: null, study: "test_registry_rsi" });
  });
});
