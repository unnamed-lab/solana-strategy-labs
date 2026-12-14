import { z } from "zod";
import { StrategySchema, type Condition, type LeftOperand, type Strategy } from "@/lib/contract/strategy";
import type { IndicatorSpec } from "@/lib/contract";
import { TimeframeSchema } from "@/lib/contract/primitives";
import { DatasetWindowSchema } from "@/lib/contract/dataset";

export function initialIndicatorParams(spec: IndicatorSpec): Record<string, number> {
  const startingValues: Record<string, number> = { period: 14, fast: 12, slow: 26, signal: 9 };
  return Object.fromEntries(spec.params.map((param) => [
    param.name,
    typeof param.default === "number" ? param.default : startingValues[param.name] ?? param.minimum ?? 1,
  ]));
}

export const BUILDER_OPERATORS = [">", "<", ">=", "<=", "crossesAbove", "crossesBelow"] as const;
export const OPERATOR_LABELS = {
  ">": "Greater than", "<": "Less than", ">=": "Greater than or equal to", "<=": "Less than or equal to",
  crossesAbove: "Crosses above", crossesBelow: "Crosses below",
} as const;

const StudySchema = z.strictObject({
  id: z.string().min(1), ind: z.string().min(1),
  period: z.number().int().min(1).max(1000), visible: z.boolean(),
  tf: TimeframeSchema.optional(),
  params: z.record(z.string(), z.number().finite()).optional(),
  component: z.string().optional(),
  oversold: z.number().min(0).max(100), overbought: z.number().min(0).max(100),
});
const RuleSchema = z.strictObject({
  id: z.string(), left: z.string(), op: z.enum(BUILDER_OPERATORS),
  right: z.string(), value: z.number().finite(), enabled: z.boolean(),
});
export const BuilderSchema = z.strictObject({
  schema: z.literal("builder/v1"), status: z.enum(["draft", "ready"]),
  name: z.string().min(1).max(120), description: z.string().max(2000),
  direction: z.enum(["long", "both"]), version: z.string().regex(/^\d+\.\d+\.\d+$/),
   timeframe: TimeframeSchema, pool_id: z.string(), months: z.union([z.literal(2), z.literal(3), z.literal(4), z.literal(6), z.literal(12)]),
  history_window: DatasetWindowSchema.transform(({ start, end }) => ({ start, end })).nullable().optional(),
  indicators: z.array(StudySchema).max(12), entry: z.array(RuleSchema).max(16), exit: z.array(RuleSchema).max(16),
  entry_logic: z.enum(["all", "any"]).optional(), exit_logic: z.enum(["all", "any"]).optional(),
  short_logic: z.enum(["all", "any"]).optional(),
  short_entry: z.array(RuleSchema).max(16),
  initial_capital: z.number().positive().max(10_000_000), risk_pct: z.number().positive().max(2),
  max_positions: z.number().int().min(1).max(10), stop_type: z.enum(["atr", "percent"]),
  atr_id: z.string(), stop_percent: z.number().positive().max(100), atr_multiple: z.number().positive().max(50),
  target_r: z.number().positive().max(50), trailing: z.boolean(), max_hold: z.number().int().min(1).max(100_000),
  fee_bps: z.number().min(0).max(1000), slippage_bps: z.number().min(0).max(1000),
});
export type BuilderConfig = z.infer<typeof BuilderSchema>;
export type BuilderIndicator = BuilderConfig["indicators"][number];
export type BuilderRule = BuilderConfig["entry"][number];

export function parseSavedBuilder(metadata: Record<string, unknown> | null | undefined): BuilderConfig | null {
  if (!metadata) return null;
  const fields = Object.fromEntries(Object.entries(metadata).filter(([key]) => key !== "preserves_document"));
  const parsed = BuilderSchema.safeParse(fields);
  return parsed.success ? parsed.data : null;
}

export const DEFAULT_BUILDER: BuilderConfig = {
  schema: "builder/v1", status: "draft", name: "EMA and RSI setup", description: "", version: "1.0.0",
  direction: "long", timeframe: "1h", pool_id: "", months: 2,
  indicators: [
    { id: "ema-1", ind: "ema", period: 20, visible: true, oversold: 30, overbought: 70 },
    { id: "rsi-1", ind: "rsi", period: 14, visible: true, oversold: 30, overbought: 70 },
    { id: "atr-1", ind: "atr", period: 14, visible: false, oversold: 30, overbought: 70 },
  ],
  entry: [{ id: "entry-1", left: "price:close", op: "crossesAbove", right: "ema-1", value: 0, enabled: true }],
  exit: [{ id: "exit-1", left: "rsi-1", op: ">", right: "number", value: 70, enabled: true }],
  short_entry: [{ id: "short-1", left: "price:close", op: "crossesBelow", right: "ema-1", value: 0, enabled: true }],
  initial_capital: 10_000, risk_pct: 0.25, max_positions: 1, stop_type: "atr", atr_id: "atr-1",
  stop_percent: 3, atr_multiple: 2, target_r: 2, trailing: false, max_hold: 96,
  fee_bps: 30, slippage_bps: 5,
};

function operand(id: string, state: BuilderConfig): LeftOperand {
  if (id.startsWith("price:")) {
    const value = id.slice(6);
    if (["open", "high", "low", "close", "volume"].includes(value)) {
      return { price: value as "open" | "high" | "low" | "close" | "volume" };
    }
  }
  const study = state.indicators.find((item) => item.id === id);
  if (!study) throw new Error("A condition references a removed indicator. Choose another operand.");
  return { ind: study.ind, ...(study.params ?? { period: study.period }),
    ...(study.component ? { component: study.component } : {}), tf: study.tf ?? state.timeframe };
}

export function conditionFromBuilder(rules: BuilderRule[], state: BuilderConfig, logic: "all" | "any" = "all"): Condition {
  const active = rules.filter((rule) => rule.enabled);
  if (!active.length) throw new Error("Entry and exit groups each need at least one enabled condition.");
  return { [logic]: active.map((rule) => ({
    left: operand(rule.left, state), op: rule.op,
    right: rule.right === "number" ? rule.value : operand(rule.right, state),
  })) };
}

export function strategyFromBuilder(input: BuilderConfig): Strategy {
  const state = BuilderSchema.parse(input);
  const atr = state.indicators.find((item) => item.id === state.atr_id && item.ind === "atr");
  if (state.stop_type === "atr" && !atr) throw new Error("Add an ATR indicator or choose a percentage stop.");
  const stop = state.stop_type === "atr"
    ? { type: "atr" as const, tf: state.timeframe, period: atr!.period, mult: state.atr_multiple }
    : { type: "percent" as const, pct: state.stop_percent };
  return StrategySchema.parse({
    schema: "strategy/v1", name: state.name, version: state.version, baseTimeframe: state.timeframe,
    entry: conditionFromBuilder(state.entry, state, state.entry_logic), exit: conditionFromBuilder(state.exit, state, state.exit_logic),
    shortEntry: state.direction === "both" ? conditionFromBuilder(state.short_entry, state, state.short_logic) : null,
    stops: { stopLoss: stop, takeProfit: { type: "rMultiple", r: state.target_r },
      trailing: state.trailing ? stop : null, maxHoldBars: state.max_hold },
    sizing: { type: "riskPct", pct: state.risk_pct },
  });
}

export function builderErrors(state: BuilderConfig): string[] {
  try { strategyFromBuilder(state); return []; }
  catch (error) {
    return error instanceof z.ZodError
      ? error.issues.map((issue) => `${issue.path.join(".")}: ${issue.message}`)
      : [error instanceof Error ? error.message : "Check strategy configuration."];
  }
}

export function operandLabel(id: string, state: BuilderConfig): string {
  if (id === "number") return "Numeric threshold";
  if (id.startsWith("price:")) return `Candle ${id.slice(6)}`;
  const study = state.indicators.find((item) => item.id === id);
  return study ? `${study.ind.toUpperCase()} ${Object.values(study.params ?? { period: study.period }).join("/")}${study.component ? ` · ${study.component}` : ""}` : "Removed indicator";
}

export function explainRules(rules: BuilderRule[], state: BuilderConfig, logic: "all" | "any" = "all"): string {
  return rules.filter((rule) => rule.enabled).map((rule) =>
    `${operandLabel(rule.left, state)} ${OPERATOR_LABELS[rule.op].toLowerCase()} ${rule.right === "number" ? rule.value : operandLabel(rule.right, state)}`,
  ).join(logic === "any" ? " OR " : " AND ") || "No enabled conditions";
}

export function minimumBuilderBars(state: BuilderConfig, document?: Strategy | null): number {
  const seconds: Record<string, number> = { "1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "12h": 43200, "1d": 86400 };
  let lag = 0;
  function inspect(condition: Condition | null | undefined): void {
    if (!condition) return;
    lag = Math.max(lag, condition.lag ?? 0);
    condition.all?.forEach(inspect); condition.any?.forEach(inspect); inspect(condition.not);
  }
  if (document) { inspect(document.entry); inspect(document.shortEntry); inspect(document.exit); }
  // Conservative UI estimate. The backend still compiles the actual candles and rules before running.
  return lag + Math.max(60, ...state.indicators.map((study) => (Math.max(study.period,
    ...Object.values(study.params ?? {})) * 2 + 2) * ((seconds[study.tf ?? state.timeframe] ?? 1) / (seconds[state.timeframe] ?? 1))));
}

export function indicatorQuery(study: BuilderIndicator): string {
  return JSON.stringify({ name: study.ind, params: study.params ?? { period: study.period }, component: study.component });
}
