import { z } from "zod";

import { resolvedParams, validateStrategy } from "@/lib/ai/strategy";
import type { IndicatorSpec } from "@/lib/contract/indicators";
import type { Condition, IndicatorRef, LeftOperand, Strategy } from "@/lib/contract/strategy";
import { BuilderSchema, DEFAULT_BUILDER, conditionFromBuilder, parseSavedBuilder, type BuilderConfig, type BuilderIndicator, type BuilderRule } from "@/lib/strategy-builder";

export type RuleSection = "entry" | "short_entry" | "exit";
export interface StrategyProjection {
  config: BuilderConfig;
  warnings: string[];
  readOnlyRules: Partial<Record<RuleSection, string[]>>;
  readOnlyFields: (keyof BuilderConfig)[];
}

const RULE_FIELDS = { entry: ["entry", "entry_logic"], short_entry: ["short_entry", "short_logic"], exit: ["exit", "exit_logic"] } as const;
const METADATA_FIELDS = ["description", "pool_id", "months", "history_window", "initial_capital", "max_positions", "fee_bps", "slippage_bps", "status"] as const;
export const SavedEditorMetadataSchema = BuilderSchema.pick({ description: true, pool_id: true, months: true, history_window: true, initial_capital: true,
  max_positions: true, fee_bps: true, slippage_bps: true, status: true }).extend({ preserves_document: z.literal(true) }).strip();

export function savedResearchConfig(metadata: Record<string, unknown> | null | undefined, document: Strategy, catalogue: IndicatorSpec[]): BuilderConfig | null {
  const preserved = SavedEditorMetadataSchema.safeParse(metadata);
  const current = preserved.success ? { ...DEFAULT_BUILDER, ...preserved.data } : parseSavedBuilder(metadata);
  if (!current) return null;
  try { return projectStrategy(document, current, catalogue).config; }
  catch { return null; }
}

function identity(ref: IndicatorRef, document: Strategy, catalogue: IndicatorSpec[]): string {
  return JSON.stringify([ref.ind, ref.tf ?? document.baseTimeframe, resolvedParams(ref, catalogue), ref.component ?? null]);
}

export function projectStrategy(document: Strategy, current: BuilderConfig, catalogue: IndicatorSpec[]): StrategyProjection {
  const strategy = validateStrategy(document, catalogue);
  const studies: BuilderIndicator[] = [];
  const ids = new Map<string, string>();
  const warnings: string[] = [];
  const readOnlyRules: StrategyProjection["readOnlyRules"] = {};
  const readOnlyFields: (keyof BuilderConfig)[] = [];
  function operand(ref: LeftOperand): string {
    if ("price" in ref) return `price:${ref.price}`;
    const key = identity(ref, strategy, catalogue);
    const found = ids.get(key);
    if (found) return found;
    const id = `document-study-${studies.length + 1}`;
    const params = resolvedParams(ref, catalogue);
    studies.push({ id, ind: ref.ind, tf: ref.tf ?? strategy.baseTimeframe, params, period: params.period ?? 14,
      ...(ref.component ? { component: ref.component } : {}), visible: true, oversold: 30, overbought: 70 });
    ids.set(key, id);
    return id;
  }
  function scan(condition: Condition | null | undefined, path: string, depth: number, issues: string[]): void {
    if (!condition) return;
    for (const ref of [condition.left, condition.right, condition.upper]) if (ref && typeof ref === "object") operand(ref);
    for (const key of ["all", "any"] as const) {
      if (!condition[key]) continue;
      if (depth > 0) issues.push(`${path}: nested ${key.toUpperCase()} group is preserved; edit its structure in JSON.`);
      condition[key].forEach((child, index) => scan(child, `${path}.${key}[${index}]`, depth + 1, issues));
    }
    if (condition.not) { issues.push(`${path}.not: NOT is preserved; edit it in JSON.`); scan(condition.not, `${path}.not`, depth + 1, issues); }
    if (condition.lag) issues.push(`${path}.lag: lag ${condition.lag} is preserved; edit it in JSON.`);
    if (condition.op === "between") issues.push(`${path}: between and its upper bound are preserved; edit them in JSON.`);
  }
  function rules(condition: Condition | null | undefined, field: RuleSection): { rows: BuilderRule[]; logic: "all" | "any" } {
    const issues: string[] = [];
    const wirePath = field === "short_entry" ? "shortEntry" : field;
    scan(condition, wirePath, 0, issues);
    if (!condition) issues.push(`${wirePath}: no signal group is configured; edit it in JSON.`);
    if ((condition?.all ?? condition?.any ?? []).length > 16) issues.push(`${wirePath}: this group exceeds the visual row limit; its full structure is preserved in JSON.`);
    const logic = condition?.any ? "any" : "all";
    if (issues.length) { readOnlyRules[field] = issues; warnings.push(...issues); return { rows: [], logic }; }
    const members = condition!.all ?? condition!.any ?? [condition!];
    return { logic, rows: members.map((leaf, index) => ({ id: `${field}-${index}`, left: operand(leaf.left!),
      op: leaf.op as BuilderRule["op"], right: typeof leaf.right === "number" ? "number" : operand(leaf.right as LeftOperand),
      value: typeof leaf.right === "number" ? leaf.right : 0, enabled: true })) };
  }
  const entry = rules(strategy.entry, "entry");
  const short = strategy.shortEntry ? rules(strategy.shortEntry, "short_entry") : { rows: [], logic: "all" as const };
  const exit = rules(strategy.exit, "exit");
  const stop = strategy.stops.stopLoss;
  const target = strategy.stops.takeProfit;
  const trailing = strategy.stops.trailing;
  for (const distance of [stop, target, trailing]) {
    if (distance?.type === "atr") operand({ ind: "atr", tf: distance.tf, period: distance.period });
  }
  const atrId = stop?.type === "atr" ? operand({ ind: "atr", tf: stop.tf, period: stop.period }) : "";
  function lock(fields: (keyof BuilderConfig)[], warning: string): void { readOnlyFields.push(...fields); warnings.push(warning); }
  if (!stop || (stop.type === "atr" && stop.tf !== strategy.baseTimeframe)) lock(["stop_type", "atr_id", "stop_percent", "atr_multiple"], "stops.stopLoss: the absent or coarser-timeframe stop is preserved; edit it in JSON.");
  if (target?.type !== "rMultiple") lock(["target_r"], "stops.takeProfit: the optional/non-R target is preserved; edit it in JSON.");
  if (!stop && !trailing) lock(["trailing"], "stops.trailing: configure a stop distance in JSON before enabling a shared-distance trailing stop.");
  else if (trailing && JSON.stringify(trailing) !== JSON.stringify(stop)) lock(["trailing"], "stops.trailing: an independent trailing distance is preserved; edit it in JSON.");
  if (!strategy.stops.maxHoldBars) lock(["max_hold"], "stops.maxHoldBars: no holding limit is configured; edit it in JSON.");
  if (strategy.sizing.type !== "riskPct" || strategy.sizing.pct > 2) lock(["risk_pct"], "sizing: the imported sizing is preserved outside the visual risk-profile controls; edit it in JSON.");
  if (studies.some((study) => study.tf !== strategy.baseTimeframe)) lock(["timeframe"], "baseTimeframe: coarser indicator timeframes are preserved; change execution alignment in JSON.");
  const config: BuilderConfig = { ...current, status: "draft", name: strategy.name, version: strategy.version,
    timeframe: strategy.baseTimeframe, direction: strategy.shortEntry ? "both" : "long", indicators: studies,
    entry: entry.rows, entry_logic: entry.logic, short_entry: short.rows, short_logic: short.logic, exit: exit.rows, exit_logic: exit.logic,
    risk_pct: strategy.sizing.type === "riskPct" ? strategy.sizing.pct : current.risk_pct,
    stop_type: stop?.type ?? current.stop_type, atr_id: atrId, stop_percent: stop?.type === "percent" ? stop.pct : current.stop_percent,
    atr_multiple: stop?.type === "atr" ? stop.mult : current.atr_multiple, target_r: target?.type === "rMultiple" ? target.r : current.target_r,
    trailing: !!trailing, max_hold: strategy.stops.maxHoldBars ?? current.max_hold };
  return { config, warnings, readOnlyRules, readOnlyFields };
}

function mapOperands(condition: Condition | null | undefined, change: (ref: IndicatorRef) => IndicatorRef): Condition | null | undefined {
  if (!condition) return condition;
  const next = { ...condition };
  for (const key of ["left", "right", "upper"] as const) {
    const value = condition[key];
    if (value && typeof value === "object" && "ind" in value) next[key] = change(value);
  }
  if (condition.all) next.all = condition.all.map((child) => mapOperands(child, change)!);
  if (condition.any) next.any = condition.any.map((child) => mapOperands(child, change)!);
  if (condition.not) next.not = mapOperands(condition.not, change);
  return next;
}

/** Patch only fields that changed in the projection. Never reconstruct unrelated trees. */
export function patchStrategy(document: Strategy, before: BuilderConfig, after: BuilderConfig, catalogue: IndicatorSpec[]): Strategy {
  const projection = projectStrategy(document, before, catalogue);
  const changed = (key: keyof BuilderConfig): boolean => JSON.stringify(before[key]) !== JSON.stringify(after[key]);
  for (const key of Object.keys(BuilderSchema.shape) as (keyof BuilderConfig)[]) {
    if (!changed(key)) continue;
    if (projection.readOnlyFields.includes(key)) throw new Error(`${key}: this preserved feature is read-only visually. Edit the complete JSON instead.`);
    const fieldSchema = key === "indicators" && after.indicators.length <= before.indicators.length
      ? z.array(BuilderSchema.shape.indicators.element) : BuilderSchema.shape[key];
    const parsed = fieldSchema.safeParse(after[key]);
    if (!parsed.success) throw new Error(`${key}: ${parsed.error.issues.map((issue) => issue.message).join("; ")}`);
  }
  let next: Strategy = { ...document, stops: { ...document.stops } };
  if (changed("name")) next.name = after.name;
  if (changed("version")) next.version = after.version;
  if (changed("indicators")) {
    const identities = new Set<string>();
    for (const study of after.indicators) {
      const key = identity({ ind: study.ind, tf: study.tf ?? after.timeframe, ...(study.params ?? { period: study.period }),
        ...(study.component ? { component: study.component } : {}) }, next, catalogue);
      if (identities.has(key)) throw new Error("Indicator settings match another study. Keep distinct parameters or use the existing study in your conditions. The applied document is unchanged.");
      identities.add(key);
    }
    function update(ref: IndicatorRef): IndicatorRef {
      const prior = before.indicators.find((study) => identity({ ind: study.ind, tf: study.tf ?? before.timeframe,
        ...(study.params ?? { period: study.period }), ...(study.component ? { component: study.component } : {}) }, document, catalogue) === identity(ref, document, catalogue));
      if (!prior) return ref;
      const study = after.indicators.find((item) => item.id === prior.id);
      if (!study) throw new Error("A condition references a removed indicator. Choose another operand before removing it.");
      const alignedTimeframe = changed("timeframe") && prior.tf === before.timeframe && study.tf === after.timeframe;
      if (study.ind !== prior.ind || (study.tf !== prior.tf && !alignedTimeframe)) throw new Error("Change preserved indicator identities and timeframes in JSON.");
      const params = study.params ?? { period: study.period };
      const priorParams = prior.params ?? { period: prior.period };
      const changes = Object.fromEntries(Object.entries(params).filter(([key, value]) => priorParams[key] !== value));
      return { ...ref, ...changes, ...(study.component !== prior.component ? { component: study.component } : {}) };
    }
    for (const key of ["entry", "shortEntry", "exit"] as const) {
      const mapped = mapOperands(next[key], update);
      if (key === "entry") next.entry = mapped!; else next[key] = mapped;
    }
    for (const key of ["stopLoss", "takeProfit", "trailing"] as const) {
      const distance = document.stops[key];
      const currentDistance = next.stops[key];
      if (distance?.type !== "atr" || currentDistance?.type !== "atr") continue;
      const oldAtr = before.indicators.find((study) => study.ind === "atr" && study.period === distance.period && (study.tf ?? before.timeframe) === distance.tf);
      if (!oldAtr) continue;
      const newAtr = after.indicators.find((study) => study.id === oldAtr.id);
      if (!newAtr) throw new Error(`stops.${key}: the stop references a removed ATR indicator.`);
      if (oldAtr.period !== newAtr.period) next.stops[key] = { ...currentDistance, period: newAtr.period };
    }
  }
  if (changed("timeframe")) {
    next.baseTimeframe = after.timeframe;
    for (const key of ["entry", "shortEntry", "exit"] as const) {
      const mapped = mapOperands(next[key], (ref) => ref.tf === before.timeframe ? { ...ref, tf: after.timeframe } : ref);
      if (key === "entry") next.entry = mapped!; else next[key] = mapped;
    }
    for (const key of ["stopLoss", "takeProfit", "trailing"] as const) {
      const stop = next.stops[key];
      if (stop?.type === "atr" && stop.tf === before.timeframe) next.stops[key] = { ...stop, tf: after.timeframe };
    }
  }
  for (const [section, fields] of Object.entries(RULE_FIELDS) as [RuleSection, readonly (keyof BuilderConfig)[]][]) {
    if (!fields.some(changed)) continue;
    if (projection.readOnlyRules[section]) throw new Error(`${section}: its preserved tree cannot be replaced by flat visual rows. Edit JSON instead.`);
    const wireKey = section === "short_entry" ? "shortEntry" : section;
    next[wireKey] = conditionFromBuilder(after[section], after, after[fields[1] as "entry_logic"]);
  }
  if (changed("direction")) {
    if (after.direction === "long") next.shortEntry = null;
    else if (!next.shortEntry) next.shortEntry = conditionFromBuilder(after.short_entry, after, after.short_logic);
  }
  if (changed("risk_pct")) next.sizing = { type: "riskPct", pct: after.risk_pct };
  const stopChanged = ["stop_type", "atr_id", "stop_percent", "atr_multiple"].some((key) => changed(key as keyof BuilderConfig));
  if (stopChanged) {
    const atr = after.indicators.find((study) => study.id === after.atr_id && study.ind === "atr");
    if (after.stop_type === "atr" && !atr) throw new Error("Add an ATR indicator or choose a percentage stop.");
    next.stops.stopLoss = after.stop_type === "atr" ? { type: "atr", tf: atr?.tf ?? after.timeframe, period: atr!.period, mult: after.atr_multiple } : { type: "percent", pct: after.stop_percent };
    if (after.trailing && !projection.readOnlyFields.includes("trailing")) next.stops.trailing = next.stops.stopLoss;
  }
  if (changed("target_r")) next.stops.takeProfit = { type: "rMultiple", r: after.target_r };
  if (changed("trailing")) {
    if (after.trailing && !next.stops.stopLoss) throw new Error("Configure a stop distance before enabling a shared-distance trailing stop.");
    next.stops.trailing = after.trailing ? next.stops.stopLoss : null;
  }
  if (changed("max_hold")) next.stops.maxHoldBars = after.max_hold;
  for (const key of METADATA_FIELDS) { if (changed(key)) BuilderSchema.shape[key].parse(after[key]); }
  return validateStrategy(next, catalogue);
}
