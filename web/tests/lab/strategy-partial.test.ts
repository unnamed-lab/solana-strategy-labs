import { describe, expect, it } from "vitest";

import { ENGINE_CATALOGUE, exportStrategy, parseStrategyJSON } from "@/lib/ai/strategy";
import { ConditionSchema, type IndicatorRef, type Strategy } from "@/lib/contract/strategy";
import { conditionFromBuilder, DEFAULT_BUILDER, strategyFromBuilder, type BuilderConfig, type BuilderIndicator } from "@/lib/strategy-builder";
import { createStrategyEditor, strategyEditorReducer, type StrategyEditorState } from "@/lib/strategy-editor";

import hybridFixture from "../../../fixtures/strategies/hybrid-trend-momentum-v2.json";

const HYBRID_TEXT = JSON.stringify(hybridFixture);

function applyJSON(state: StrategyEditorState, text: string): StrategyEditorState {
  const drafted = strategyEditorReducer(state, { type: "json-draft", text });
  return strategyEditorReducer(drafted, { type: "apply-json", text, catalogue: ENGINE_CATALOGUE });
}

function importedHybrid(): StrategyEditorState {
  return applyJSON(createStrategyEditor(DEFAULT_BUILDER), HYBRID_TEXT);
}

function exportedDocument(state: StrategyEditorState): Strategy {
  if (!state.document) throw new Error("Expected an applied canonical strategy document.");
  return parseStrategyJSON(exportStrategy(state.document));
}

function findStudy(state: StrategyEditorState, ind: string, period: number, tf = state.config.timeframe, component?: string): BuilderIndicator {
  const study = state.config.indicators.find((item) => item.ind === ind && item.period === period
    && (item.tf ?? state.config.timeframe) === tf && item.component === component);
  if (!study) throw new Error(`Missing projected study: ${ind} ${period} ${tf} ${component ?? ""}`);
  return study;
}

function changePeriod(state: StrategyEditorState, id: string, period: number): StrategyEditorState {
  return strategyEditorReducer(state, {
    type: "edit",
    patch: (current) => ({ indicators: current.indicators.map((study) => study.id === id
      ? { ...study, period, params: { ...(study.params ?? { period: study.period }), period } }
      : study) }),
    catalogue: ENGINE_CATALOGUE,
  });
}

function hybridWithRSI21(): Strategy {
  const expected = parseStrategyJSON(HYBRID_TEXT);
  const rsi: IndicatorRef = { ind: "rsi", tf: "15m", period: 21 };
  expected.entry.all![3]!.left = { ...rsi };
  expected.entry.all![4]!.left = { ...rsi };
  expected.shortEntry!.all![3]!.left = { ...rsi };
  expected.shortEntry!.all![4]!.left = { ...rsi };
  expected.exit!.any![0]!.all![0]!.left = { ...rsi };
  expected.exit!.any![1]!.all![0]!.left = { ...rsi };
  return expected;
}

function syntheticPreservedDocument(): Strategy {
  const document = parseStrategyJSON(HYBRID_TEXT);
  document.name = "Synthetic NOT, lag, between and coarser timeframe regression";
  document.entry = { not: { any: [
    { left: { price: "close" }, op: "between", right: { ind: "ema", tf: "4h", period: 20 },
      upper: { ind: "ema", tf: "4h", period: 50 }, lag: 2 },
    { left: { ind: "ema", tf: "15m", period: 50 }, op: ">", right: { price: "close" } },
  ] } };
  document.shortEntry = { all: [{ not: {
    left: { ind: "ema", tf: "4h", period: 50 }, op: ">=", right: { ind: "ema", tf: "4h", period: 20 }, lag: 1,
  } }] };
  document.exit!.any!.push({ not: {
    left: { ind: "ema", tf: "4h", period: 50 }, op: "crossesBelow", right: { ind: "ema", tf: "4h", period: 20 }, lag: 3,
  } });
  return parseStrategyJSON(exportStrategy(document));
}

function appliedSnapshot(state: StrategyEditorState): Pick<StrategyEditorState,
  "config" | "document" | "warnings" | "readOnlyRules" | "readOnlyFields" | "visualError"> {
  return { config: state.config, document: state.document, warnings: state.warnings,
    readOnlyRules: state.readOnlyRules, readOnlyFields: state.readOnlyFields, visualError: state.visualError };
}

function metadata(config: BuilderConfig): Pick<BuilderConfig,
  "description" | "pool_id" | "months" | "initial_capital" | "max_positions" | "fee_bps" | "slippage_bps" | "status"> {
  return { description: config.description, pool_id: config.pool_id, months: config.months,
    initial_capital: config.initial_capital, max_positions: config.max_positions, fee_bps: config.fee_bps,
    slippage_bps: config.slippage_bps, status: config.status };
}

describe("canonical strategies with partially editable visual projections", () => {
  it("applies the exact hybrid fixture to every supported control without flattening its exits", () => {
    // #given
    const initial = createStrategyEditor({ ...DEFAULT_BUILDER, description: "Synthetic local editor metadata",
      pool_id: "synthetic-pool", months: 6, initial_capital: 25_000, max_positions: 3, fee_bps: 42, slippage_bps: 9 });
    const expected = parseStrategyJSON(HYBRID_TEXT);
    // #when
    const next = applyJSON(initial, HYBRID_TEXT);
    // #then
    expect({ document: next.document, name: next.config.name, version: next.config.version,
      timeframe: next.config.timeframe, direction: next.config.direction,
      entry: ConditionSchema.parse(conditionFromBuilder(next.config.entry, next.config, next.config.entry_logic)),
      shortEntry: ConditionSchema.parse(conditionFromBuilder(next.config.short_entry, next.config, next.config.short_logic)),
      entryCount: next.config.entry.length, shortCount: next.config.short_entry.length,
      studies: next.config.indicators.map(({ ind, tf, params, component }) => ({ ind, tf, params, component })),
      stop: { type: next.config.stop_type, atr: findStudy(next, "atr", 14).id === next.config.atr_id,
        multiple: next.config.atr_multiple, target: next.config.target_r, trailing: next.config.trailing,
        maxHold: next.config.max_hold, risk: next.config.risk_pct },
      metadata: metadata(next.config), lockedSections: Object.keys(next.readOnlyRules),
      warnsAboutExit: next.warnings.length > 0 && next.warnings.every((warning) => warning.startsWith("exit.")),
      visualError: next.visualError, importError: next.importError, jsonDraft: next.jsonDraft,
    }).toEqual({ document: expected, name: expected.name, version: "2.0.0", timeframe: "15m", direction: "both",
      entry: expected.entry, shortEntry: expected.shortEntry, entryCount: 8, shortCount: 8,
      studies: [
        { ind: "ema", tf: "15m", params: { period: 20 }, component: undefined },
        { ind: "ema", tf: "15m", params: { period: 50 }, component: undefined },
        { ind: "rsi", tf: "15m", params: { period: 14 }, component: undefined },
        { ind: "stoch", tf: "15m", params: { period: 14, smoothing: 3 }, component: "k" },
        { ind: "stoch", tf: "15m", params: { period: 14, smoothing: 3 }, component: "d" },
        { ind: "bbands", tf: "15m", params: { period: 20, deviations: 2 }, component: "lower" },
        { ind: "bbands", tf: "15m", params: { period: 20, deviations: 2 }, component: "upper" },
        { ind: "atr", tf: "15m", params: { period: 14 }, component: undefined },
      ],
      stop: { type: "atr", atr: true, multiple: 2, target: 3, trailing: false, maxHold: 96, risk: 1 },
      metadata: metadata(initial.config), lockedSections: ["exit"], warnsAboutExit: true,
      visualError: null, importError: null, jsonDraft: null,
    });
  });

  it("changes RSI 14 to 21 in long, short and nested exits while preserving every unrelated field", () => {
    // #given
    const initial = importedHybrid();
    const rsi = findStudy(initial, "rsi", 14);
    // #when
    const next = changePeriod(initial, rsi.id, 21);
    // #then
    expect({ exported: exportedDocument(next), original: initial.document, visualError: next.visualError,
      period: next.config.indicators.find((study) => study.id === rsi.id)?.period,
      params: next.config.indicators.find((study) => study.id === rsi.id)?.params,
    }).toEqual({ exported: hybridWithRSI21(), original: parseStrategyJSON(HYBRID_TEXT),
      visualError: null, period: 21, params: { period: 21 } });
  });

  it("patches only the selected Bollinger component by ID when the study list is reordered", () => {
    // #given
    const initial = importedHybrid();
    const lower = findStudy(initial, "bbands", 20, "15m", "lower");
    const expected = parseStrategyJSON(HYBRID_TEXT);
    expected.entry.all![7]!.right = { ind: "bbands", tf: "15m", period: 20, deviations: 3, component: "lower" };
    // #when
    const next = strategyEditorReducer(initial, { type: "edit", catalogue: ENGINE_CATALOGUE,
      patch: (current) => ({ indicators: [...current.indicators].reverse().map((study) => study.id === lower.id
        ? { ...study, params: { ...study.params, deviations: 3 } } : study) }) });
    // #then
    expect({ exported: exportedDocument(next), visualError: next.visualError }).toEqual({ exported: expected, visualError: null });
  });

  it("accepts NOT, lag, between and coarser timeframes and retains them through supported edits", () => {
    // #given
    const document = syntheticPreservedDocument();
    const initial = applyJSON(createStrategyEditor(DEFAULT_BUILDER), exportStrategy(document));
    // #when
    const next = strategyEditorReducer(initial, { type: "edit", patch: { name: "Synthetic renamed preserved rules",
      risk_pct: 0.75, target_r: 4, max_hold: 72 }, catalogue: ENGINE_CATALOGUE });
    // #then
    expect({ exported: exportedDocument(next), importError: initial.importError, visualError: next.visualError,
      lockedSections: Object.keys(next.readOnlyRules).sort(), alignmentLocked: next.readOnlyFields.includes("timeframe"),
      warnings: ["NOT", "lag", "between", "coarser"].map((feature) => next.warnings.some((warning) => warning.includes(feature))),
    }).toEqual({ exported: { ...document, name: "Synthetic renamed preserved rules", sizing: { type: "riskPct", pct: 0.75 },
      stops: { ...document.stops, takeProfit: { type: "rMultiple", r: 4 }, maxHoldBars: 72 } },
      importError: null, visualError: null, lockedSections: ["entry", "exit", "short_entry"], alignmentLocked: true,
      warnings: [true, true, true, true] });
  });

  it("patches coarser EMA references inside NOT and between upper bounds without touching native EMA references", () => {
    // #given
    const document = syntheticPreservedDocument();
    const initial = applyJSON(createStrategyEditor(DEFAULT_BUILDER), exportStrategy(document));
    const ema = findStudy(initial, "ema", 50, "4h");
    const expected = structuredClone(document);
    const replacement: IndicatorRef = { ind: "ema", tf: "4h", period: 55 };
    expected.entry.not!.any![0]!.upper = { ...replacement };
    expected.shortEntry!.all![0]!.not!.left = { ...replacement };
    expected.exit!.any![2]!.not!.left = { ...replacement };
    // #when
    const next = changePeriod(initial, ema.id, 55);
    // #then
    expect({ exported: exportedDocument(next), visualError: next.visualError, original: initial.document })
      .toEqual({ exported: expected, visualError: null, original: document });
  });

  it("refuses a flat visual overwrite of a read-only nested exit tree and keeps the canonical document", () => {
    // #given
    const initial = importedHybrid();
    // #when
    const next = strategyEditorReducer(initial, { type: "edit", patch: { exit_logic: "all",
      exit: [{ id: "synthetic-overwrite", left: "price:close", op: ">", right: "number", value: 0, enabled: true }] },
      catalogue: ENGINE_CATALOGUE });
    // #then
    expect({ sameDocument: next.document === initial.document, exported: exportedDocument(next),
      errorNamesExit: next.visualError?.includes("exit"), warnings: next.warnings, locks: next.readOnlyRules,
    }).toEqual({ sameDocument: true, exported: parseStrategyJSON(HYBRID_TEXT), errorNamesExit: true,
      warnings: initial.warnings, locks: initial.readOnlyRules });
  });

  it.each([
    ["schema version", { ...hybridFixture, schema: "strategy/v2" }],
    ["unknown root field", { ...hybridFixture, unexpected: true }],
    ["unknown nested field", { ...hybridFixture, exit: { not: {
      left: { ind: "rsi", tf: "15m", period: 14 }, op: "<", right: 35, unexpected: true,
    } } }],
    ["unsupported indicator parameter", { ...hybridFixture, entry: { not: {
      left: { ind: "rsi", tf: "15m", period: 14, smoothing: 3 }, op: ">", right: 50,
    } } }],
    ["empty group", { ...hybridFixture, entry: { all: [] } }],
    ["missing between upper bound", { ...hybridFixture, entry: {
      left: { ind: "rsi", tf: "15m", period: 14 }, op: "between", right: 35,
    } }],
  ])("rejects invalid %s atomically without changing the applied document, projection or history", (_label, invalid) => {
    // #given
    const imported = importedHybrid();
    const edited = changePeriod(imported, findStudy(imported, "rsi", 14).id, 21);
    const initial = strategyEditorReducer(edited, { type: "undo" });
    const text = JSON.stringify(invalid);
    // #when
    const next = applyJSON(initial, text);
    // #then
    expect({ sameDocument: next.document === initial.document, sameConfig: next.config === initial.config,
      sameWarnings: next.warnings === initial.warnings, sameLocks: next.readOnlyRules === initial.readOnlyRules,
      sameHistory: next.history === initial.history, sameFuture: next.future === initial.future,
      draft: next.jsonDraft, hasError: Boolean(next.importError), notice: next.importNotice,
    }).toEqual({ sameDocument: true, sameConfig: true, sameWarnings: true, sameLocks: true,
      sameHistory: true, sameFuture: true, draft: text, hasError: true, notice: null });
  });

  it("undoes and redoes both canonical edits and partial-editability warnings with their projections", () => {
    // #given
    const initial = createStrategyEditor(DEFAULT_BUILDER);
    const imported = applyJSON(initial, HYBRID_TEXT);
    const edited = changePeriod(imported, findStudy(imported, "rsi", 14).id, 21);
    // #when
    const undoEdit = strategyEditorReducer(edited, { type: "undo" });
    const undoImport = strategyEditorReducer(undoEdit, { type: "undo" });
    const redoImport = strategyEditorReducer(undoImport, { type: "redo" });
    const redoEdit = strategyEditorReducer(redoImport, { type: "redo" });
    // #then
    expect([undoEdit, undoImport, redoImport, redoEdit].map(appliedSnapshot))
      .toEqual([imported, initial, imported, edited].map(appliedSnapshot));
  });

  it("a second flat import removes the first document's unsupported tree, warnings and coarser studies", () => {
    // #given
    const first = applyJSON(createStrategyEditor(DEFAULT_BUILDER), exportStrategy(syntheticPreservedDocument()));
    const flat = strategyFromBuilder(DEFAULT_BUILDER);
    // #when
    const next = applyJSON(first, exportStrategy(flat));
    // #then
    expect({ document: next.document, warnings: next.warnings, locks: next.readOnlyRules,
      lockedFields: next.readOnlyFields, shorts: next.config.short_entry, direction: next.config.direction,
      studies: next.config.indicators.map((study) => [study.ind, study.tf]),
      importError: next.importError, visualError: next.visualError, jsonDraft: next.jsonDraft,
    }).toEqual({ document: flat, warnings: [], locks: {}, lockedFields: [], shorts: [], direction: "long",
      studies: [["ema", "1h"], ["rsi", "1h"], ["atr", "1h"]],
      importError: null, visualError: null, jsonDraft: null });
  });

  it("loads saved canonical rules with saved metadata and preserves both through an export and reload", () => {
    // #given
    const document = hybridWithRSI21();
    const savedConfig: BuilderConfig = { ...DEFAULT_BUILDER, name: "Stale projection must not replace canonical rules",
      description: "Synthetic saved metadata", pool_id: "synthetic-saved-pool", months: 12,
      initial_capital: 45_000, max_positions: 4, fee_bps: 55, slippage_bps: 11, status: "ready" };
    const dirty = applyJSON(importedHybrid(), "{");
    // #when
    const loaded = strategyEditorReducer(dirty, { type: "load", config: savedConfig, document, catalogue: ENGINE_CATALOGUE });
    const reloaded = strategyEditorReducer(createStrategyEditor(DEFAULT_BUILDER), {
      type: "load", config: loaded.config, document: exportedDocument(loaded), catalogue: ENGINE_CATALOGUE,
    });
    // #then
    expect([loaded, reloaded].map((state) => ({ document: exportedDocument(state), metadata: metadata(state.config),
      name: state.config.name, timeframe: state.config.timeframe, direction: state.config.direction,
      rsi: findStudy(state, "rsi", 21).params, hasWarning: state.warnings.length > 0,
      history: state.history, future: state.future, jsonDraft: state.jsonDraft,
      importError: state.importError, visualError: state.visualError,
    }))).toEqual([loaded, reloaded].map(() => ({ document, metadata: metadata(savedConfig), name: document.name,
      timeframe: "15m", direction: "both", rsi: { period: 21 }, hasWarning: true,
      history: [], future: [], jsonDraft: null, importError: null, visualError: null,
    })));
  });
});
