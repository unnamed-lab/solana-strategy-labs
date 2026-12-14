import { ENGINE_CATALOGUE, parseStrategyJSON, sameStrategyMeaning, validateStrategy } from "@/lib/ai/strategy";
import type { IndicatorSpec } from "@/lib/contract/indicators";
import type { Strategy } from "@/lib/contract/strategy";
import { strategyFromBuilder, type BuilderConfig } from "@/lib/strategy-builder";
import { patchStrategy, projectStrategy, type StrategyProjection } from "@/lib/strategy-projection";

interface EditorSnapshot {
  config: BuilderConfig;
  appliedConfig: BuilderConfig;
  document: Strategy | null;
  visualError: string | null;
  warnings: string[];
  readOnlyRules: StrategyProjection["readOnlyRules"];
  readOnlyFields: StrategyProjection["readOnlyFields"];
}
export interface StrategyEditorState extends EditorSnapshot {
  catalogue: IndicatorSpec[];
  jsonDraft: string | null;
  importError: string | null;
  importNotice: string | null;
  history: EditorSnapshot[];
  future: EditorSnapshot[];
}

export type BuilderPatch = Partial<BuilderConfig> | ((current: BuilderConfig) => Partial<BuilderConfig>);
export type StrategyEditorAction =
  | { type: "edit"; patch: BuilderPatch; catalogue?: IndicatorSpec[] }
  | { type: "json-draft"; text: string }
  | { type: "discard-json" }
  | { type: "apply-json"; text: string; catalogue: IndicatorSpec[] }
  | { type: "apply-document"; document: Strategy; catalogue: IndicatorSpec[] }
  | { type: "replace"; config: BuilderConfig }
  | { type: "load"; config: BuilderConfig; document?: Strategy; catalogue?: IndicatorSpec[] }
  | { type: "undo" | "redo" };

export function createStrategyEditor(config: BuilderConfig): StrategyEditorState {
  return { config, appliedConfig: config, document: strategyFromBuilder(config), catalogue: ENGINE_CATALOGUE,
    visualError: null, warnings: [], readOnlyRules: {}, readOnlyFields: [], jsonDraft: null,
    importError: null, importNotice: null, history: [], future: [] };
}
function snapshot(state: StrategyEditorState): EditorSnapshot {
  return { config: state.config, appliedConfig: state.appliedConfig, document: state.document, visualError: state.visualError,
    warnings: state.warnings, readOnlyRules: state.readOnlyRules, readOnlyFields: state.readOnlyFields };
}
function checkpoint(state: StrategyEditorState): StrategyEditorState {
  return { ...state, history: [...state.history.slice(-49), snapshot(state)], future: [], importNotice: null };
}
function imported(state: StrategyEditorState, document: Strategy, catalogue: IndicatorSpec[]): StrategyEditorState {
  const canonical = validateStrategy(document, catalogue);
  const projection = projectStrategy(canonical, state.config, catalogue);
  return { ...checkpoint(state), ...projection, appliedConfig: projection.config, document: canonical, catalogue,
    visualError: null, jsonDraft: null, importError: null,
    importNotice: `${projection.warnings.length ? "Valid strategy imported, partially editable" : "JSON applied to the visual builder"}. Unsaved locally; no backtest was started. Pool, history, description and execution costs were retained.` };
}

export function strategyEditorReducer(state: StrategyEditorState, action: StrategyEditorAction): StrategyEditorState {
  switch (action.type) {
    case "edit":
    case "replace": {
      let config = action.type === "replace" ? action.config : { ...state.config,
        ...(typeof action.patch === "function" ? action.patch(state.config) : action.patch) };
      if (config.timeframe !== state.appliedConfig.timeframe) config = { ...config,
        indicators: config.indicators.map((study) => study.tf === state.appliedConfig.timeframe ? { ...study, tf: config.timeframe } : study) };
      const catalogue = action.type === "edit" ? action.catalogue ?? state.catalogue : state.catalogue;
      try {
        if (!state.document) throw new Error("Apply a valid strategy document first.");
        const document = patchStrategy(state.document, state.appliedConfig, config, catalogue);
        const projection = projectStrategy(document, config, catalogue);
        return { ...checkpoint(state), config, appliedConfig: config, document, catalogue, visualError: null,
          warnings: projection.warnings, readOnlyRules: projection.readOnlyRules, readOnlyFields: projection.readOnlyFields };
      } catch (failure) {
        return { ...checkpoint(state), config, visualError: failure instanceof Error ? failure.message : "Visual edit could not be applied. The last valid document is preserved." };
      }
    }
    case "json-draft":
      return { ...state, jsonDraft: action.text, importError: null, importNotice: null };
    case "discard-json":
      return { ...state, jsonDraft: null, importError: null, importNotice: "JSON draft discarded. Showing the current applied strategy." };
    case "apply-json":
    case "apply-document":
      try { return imported(state, action.type === "apply-json" ? parseStrategyJSON(action.text, action.catalogue) : action.document, action.catalogue); }
      catch (failure) { return { ...state, importNotice: null, importError: failure instanceof Error ? failure.message : "Import failed. Current strategy unchanged." }; }
    case "load": {
      if (!action.document) return createStrategyEditor(action.config);
      const catalogue = action.catalogue ?? state.catalogue;
      const next = imported({ ...state, config: action.config }, action.document, catalogue);
      let config = { ...next.config, status: action.config.status };
      try {
        if (sameStrategyMeaning(action.document, strategyFromBuilder(action.config), catalogue)) config = action.config;
      } catch { /* A partial projection intentionally cannot reconstruct the full document. */ }
      return { ...next, config, appliedConfig: config, history: [], future: [], importNotice: null };
    }
    case "undo":
    case "redo": {
      if (state.jsonDraft !== null) return state;
      const source = action.type === "undo" ? state.history : state.future;
      const previous = source.at(-1);
      if (!previous) return state;
      return { ...state, ...previous, importError: null, importNotice: null,
        history: action.type === "undo" ? source.slice(0, -1) : [...state.history, snapshot(state)],
        future: action.type === "redo" ? source.slice(0, -1) : [...state.future, snapshot(state)] };
    }
  }
}
