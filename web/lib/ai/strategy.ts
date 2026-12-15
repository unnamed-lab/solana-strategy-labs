import { z } from "zod";

import { IndicatorCatalogueSchema, type IndicatorSpec } from "@/lib/contract/indicators";
import { StrategySchema, formatIssues, type Condition, type IndicatorRef, type LeftOperand, type Strategy } from "@/lib/contract/strategy";
import { BuilderSchema, BUILDER_OPERATORS, strategyFromBuilder, type BuilderConfig, type BuilderIndicator, type BuilderRule } from "@/lib/strategy-builder";

import generated from "./strategy-specification.json" with { type: "json" };

export const STRATEGY_SPECIFICATION = generated;
export const ENGINE_CATALOGUE = IndicatorCatalogueSchema.parse({ indicators: generated.indicators }).indicators;
export const MAX_STRATEGY_BYTES = 32_768;

export class StrategyDraftError extends Error {
  constructor(message: string) { super(message); this.name = "StrategyDraftError"; }
}

function checkDepth(value: unknown, depth = 0): void {
  if (depth > 24) throw new StrategyDraftError("JSON is too deeply nested. Flatten the rule groups.");
  if (Array.isArray(value)) {
    if (value.length > 64) throw new StrategyDraftError("A rule group can contain at most 64 members.");
    value.forEach((item) => checkDepth(item, depth + 1));
  } else if (value !== null && typeof value === "object") {
    for (const [key, child] of Object.entries(value)) {
      if (["__proto__", "prototype", "constructor"].includes(key)) throw new StrategyDraftError("Unsafe JSON property refused.");
      checkDepth(child, depth + 1);
    }
  }
}

export function parseStrategyJSON(text: string, catalogue = ENGINE_CATALOGUE): Strategy {
  if (!text.trim()) throw new StrategyDraftError("JSON is empty. Paste one strategy/v1 document, then apply it.");
  if (new TextEncoder().encode(text).length > MAX_STRATEGY_BYTES) throw new StrategyDraftError("Strategy JSON exceeds 32 KB.");
  let value: unknown;
  try { value = JSON.parse(text); }
  catch { throw new StrategyDraftError("Invalid JSON. Paste one strategy/v1 document without surrounding prose."); }
  checkDepth(value);
  if (value && typeof value === "object" && "schema" in value && value.schema !== "strategy/v1") {
    throw new StrategyDraftError("Unsupported schema version at schema. This editor accepts strategy/v1 only.");
  }
  try { return validateStrategy(value, catalogue); }
  catch (error) {
    if (error instanceof z.ZodError) throw new StrategyDraftError(`Invalid strategy configuration. ${formatIssues(error).map((issue) => `${issue.path || "strategy"}: ${issue.message}`).slice(0, 8).join("; ")}`);
    throw error;
  }
}

export function resolvedParams(ref: IndicatorRef, catalogue: IndicatorSpec[]): Record<string, number> {
  const spec = catalogue.find((item) => item.name === ref.ind);
  if (!spec) throw new StrategyDraftError(`Unsupported indicator: ${ref.ind}. Use the published registry.`);
  const params: Record<string, number> = {};
  const supplied = Object.entries(ref).filter(([key, value]) => !["ind", "tf", "component"].includes(key) && value != null);
  for (const [key] of supplied) if (!spec.params.some((param) => param.name === key)) throw new StrategyDraftError(`${ref.ind} does not support parameter ${key}.`);
  for (const param of spec.params) {
    const value = supplied.find(([key]) => key === param.name)?.[1] ?? param.default;
    if (typeof value !== "number" || !Number.isFinite(value) || (param.type === "int" && !Number.isInteger(value)) ||
      (param.minimum !== null && value < param.minimum) || (param.maximum !== null && value > param.maximum)) {
      throw new StrategyDraftError(`${ref.ind}.${param.name}: supply a valid ${param.type} between ${param.minimum ?? "the minimum"} and ${param.maximum ?? "the maximum"}.`);
    }
    params[param.name] = value;
  }
  if (ref.ind === "macd" && params.fast! >= params.slow!) throw new StrategyDraftError("macd.fast must be shorter than macd.slow.");
  if (spec.component_outputs.length ? !ref.component || !spec.component_outputs.includes(ref.component) : ref.component != null) {
    throw new StrategyDraftError(`${ref.ind}.component: ${spec.component_outputs.length ? `choose ${spec.component_outputs.join(", ")}` : "this indicator has one output and takes no component"}.`);
  }
  return params;
}

export function validateStrategy(value: unknown, catalogue = ENGINE_CATALOGUE): Strategy {
  checkDepth(value);
  const strategy = StrategySchema.parse(value);
  function visit(condition: Condition | null | undefined, path: string, depth = 1): void {
    if (!condition) return;
    if (depth > generated.limits.condition_depth) throw new StrategyDraftError("Rule nesting exceeds the engine's eight-level limit.");
    for (const [key, operand] of [["left", condition.left], ["right", condition.right], ["upper", condition.upper]] as const) {
      if (operand && typeof operand === "object" && "ind" in operand) {
        try { resolvedParams(operand, catalogue); }
        catch (failure) { throw new StrategyDraftError(`${path}.${key}: ${failure instanceof Error ? failure.message : "Check indicator parameters."}`); }
        const spec = catalogue.find((item) => item.name === operand.ind);
        if (spec?.audit.native_timeframe_only === true && operand.tf && operand.tf !== strategy.baseTimeframe) {
          throw new StrategyDraftError(`${operand.ind} requires the native ${strategy.baseTimeframe} execution timeframe; resampled pattern detection is not supported.`);
        }
      }
    }
    for (const group of ["all", "any"] as const) condition[group]?.forEach((child, index) => visit(child, `${path}.${group}[${index}]`, depth + 1));
    if (condition.not) visit(condition.not, `${path}.not`, depth + 1);
  }
  for (const key of ["entry", "exit", "shortEntry"] as const) visit(strategy[key], key);
  return strategy;
}

export function exportStrategy(strategy: Strategy, catalogue = ENGINE_CATALOGUE): string {
  return JSON.stringify(validateStrategy(strategy, catalogue), null, 2);
}

/** Only a whole fenced JSON response is accepted; prose containing braces is not a draft. */
export function parseAssistantDraft(text: string, catalogue = ENGINE_CATALOGUE): Strategy {
  const trimmed = text.trim();
  if (!trimmed.startsWith("```")) return parseStrategyJSON(trimmed, catalogue);
  const lines = trimmed.split("\n");
  if (!["```", "```json"].includes(lines[0]!.trim()) || lines.at(-1)?.trim() !== "```") {
    throw new StrategyDraftError("Expected one complete JSON document, optionally in one json code fence.");
  }
  return parseStrategyJSON(lines.slice(1, -1).join("\n"), catalogue);
}

export function builderFromStrategy(document: Strategy, current: BuilderConfig, catalogue = ENGINE_CATALOGUE): BuilderConfig {
  const strategy = validateStrategy(document, catalogue);
  if (!["15m", "1h", "4h", "1d"].includes(strategy.baseTimeframe)) throw new StrategyDraftError("Valid strategy, unsupported visual capability at baseTimeframe. Choose 15m, 1h, 4h or 1d. Current strategy unchanged.");
  const studies: BuilderIndicator[] = [];
  const ids = new Map<string, string>();
  function operand(ref: LeftOperand): string {
    if ("price" in ref) return `price:${ref.price}`;
    if (ref.tf && ref.tf !== strategy.baseTimeframe) throw new StrategyDraftError("The visual editor cannot represent coarser-timeframe operands yet. Original strategy unchanged.");
    const params = resolvedParams(ref, catalogue);
    const identity = JSON.stringify([ref.ind, params, ref.component ?? null]);
    const prior = ids.get(identity);
    if (prior) return prior;
    const id = `import-${studies.length + 1}`;
    ids.set(identity, id);
    studies.push({ id, ind: ref.ind, period: params.period ?? 14, params, ...(ref.component ? { component: ref.component } : {}), visible: true, oversold: 30, overbought: 70 });
    return id;
  }
  function rules(condition: Condition | null | undefined, label: string): { rules: BuilderRule[]; logic: "all" | "any" } {
    if (!condition) throw new StrategyDraftError(`${label}: the visual editor currently requires an explicit rule group.`);
    const logic = condition.any ? "any" : "all";
    const members = condition.all ?? condition.any ?? [condition];
    return { logic, rules: members.map((rule, index) => {
      if (rule.all || rule.any || rule.not || rule.lag || rule.upper || !rule.left || !rule.op || rule.right == null || rule.op === "between") {
        throw new StrategyDraftError(`${label}: nested groups, NOT, lag and between are engine-valid but not yet visually editable. No rules were dropped.`);
      }
      if (!BUILDER_OPERATORS.some((op) => op === rule.op)) throw new StrategyDraftError(`${label}: unsupported comparison.`);
      return { id: `${label}-${index}`, left: operand(rule.left), op: rule.op, right: typeof rule.right === "number" ? "number" : operand(rule.right),
        value: typeof rule.right === "number" ? rule.right : 0, enabled: true };
    }) };
  }
  const entry = rules(strategy.entry, "entry");
  const exit = rules(strategy.exit, "exit");
  const short = strategy.shortEntry ? rules(strategy.shortEntry, "short") : null;
  const stop = strategy.stops.stopLoss;
  const target = strategy.stops.takeProfit;
  if (!stop || target?.type !== "rMultiple" || !strategy.stops.maxHoldBars || strategy.sizing.type !== "riskPct") {
    throw new StrategyDraftError("The visual editor requires a stop, R-multiple target, holding limit and riskPct sizing. No defaults were substituted.");
  }
  if (strategy.stops.trailing && stableJSON(strategy.stops.trailing) !== stableJSON(stop)) throw new StrategyDraftError("Valid strategy, unsupported visual capability at stops.trailing: the trailing distance must match the stop distance. Current strategy unchanged.");
  if (stop.type === "atr" && stop.tf !== strategy.baseTimeframe) throw new StrategyDraftError("ATR stops must use the execution timeframe in the visual editor.");
  const atrId = stop.type === "atr" ? operand({ ind: "atr", period: stop.period, tf: stop.tf }) : "";
  const parsed = BuilderSchema.safeParse({ ...current, status: "draft", name: strategy.name, version: strategy.version,
    timeframe: strategy.baseTimeframe, direction: short ? "both" : "long", indicators: studies,
    entry: entry.rules, entry_logic: entry.logic, exit: exit.rules, exit_logic: exit.logic,
    short_entry: short?.rules ?? [], short_logic: short?.logic ?? "all", risk_pct: strategy.sizing.pct,
    stop_type: stop.type, atr_id: atrId, stop_percent: stop.type === "percent" ? stop.pct : current.stop_percent,
    atr_multiple: stop.type === "atr" ? stop.mult : current.atr_multiple, target_r: target.r,
    trailing: !!strategy.stops.trailing, max_hold: strategy.stops.maxHoldBars });
  if (!parsed.success) throw new StrategyDraftError(`Valid strategy cannot be represented by the visual builder. ${formatIssues(parsed.error).map((issue) => `${issue.path}: ${issue.message}`).join("; ")}. Current strategy unchanged.`);
  const next = parsed.data;
  if (!sameStrategyMeaning(strategy, strategyFromBuilder(next), catalogue)) {
    throw new StrategyDraftError("The visual editor cannot round-trip this strategy without changing its meaning. Current strategy unchanged.");
  }
  return next;
}

function stableJSON(value: unknown): string {
  function sorted(item: unknown): unknown {
    if (Array.isArray(item)) return item.map(sorted);
    if (item && typeof item === "object") return Object.fromEntries(Object.entries(item).sort(([a], [b]) => a.localeCompare(b)).map(([key, child]) => [key, sorted(child)]));
    return item;
  }
  return JSON.stringify(sorted(value));
}

/** Compare engine meaning, allowing explicit defaults and one-member AND/OR wrappers. */
export function sameStrategyMeaning(left: Strategy, right: Strategy, catalogue = ENGINE_CATALOGUE): boolean {
  function normalise(document: Strategy): unknown {
    const strategy = validateStrategy(document, catalogue);
    function visit(value: unknown): unknown {
      if (Array.isArray(value)) return value.map(visit);
      if (!value || typeof value !== "object") return value;
      const record = value as Record<string, unknown>;
      if (typeof record.ind === "string") {
        const ref = record as IndicatorRef;
        return { ind: ref.ind, tf: ref.tf ?? strategy.baseTimeframe, ...resolvedParams(ref, catalogue), ...(ref.component ? { component: ref.component } : {}) };
      }
      if (Array.isArray(record.all) && record.all.length === 1) return visit(record.all[0]);
      if (Array.isArray(record.any) && record.any.length === 1) return visit(record.any[0]);
      return Object.fromEntries(Object.entries(record).filter(([key, child]) => child != null && !(key === "lag" && child === 0)).map(([key, child]) => [key, visit(child)]));
    }
    return visit(strategy);
  }
  return stableJSON(normalise(left)) === stableJSON(normalise(right));
}

export interface StrategyChange { path: string; before: string; after: string }

export function compareStrategies(before: Strategy, after: Strategy): StrategyChange[] {
  const changes: StrategyChange[] = [];
  function walk(left: unknown, right: unknown, path: string): void {
    if (JSON.stringify(left) === JSON.stringify(right)) return;
    if (left && right && typeof left === "object" && typeof right === "object" && !Array.isArray(left) && !Array.isArray(right)) {
      for (const key of new Set([...Object.keys(left), ...Object.keys(right)])) {
        walk((left as Record<string, unknown>)[key], (right as Record<string, unknown>)[key], path ? `${path}.${key}` : key);
      }
    } else changes.push({ path, before: JSON.stringify(left) ?? "Absent", after: JSON.stringify(right) ?? "Absent" });
  }
  walk(before, after, "");
  return changes;
}
