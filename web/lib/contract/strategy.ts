import { z } from "zod";

import {
  FieldError,
  Num,
  PercentNum,
  PositiveNum,
  TimeframeSchema,
  resamplesFrom,
} from "./primitives";

/**
 * The rule DSL, mirroring `backend/src/strategy_lab/strategy/schema.py`.
 *
 * Shape errors are reported by field path, in the same words the backend uses,
 * so the builder can key a message to the row that produced it. Semantic checks
 * that the backend performs at the document level (sizing needs a stop, a
 * timeframe must resample from the base) are repeated here so a user sees the
 * problem before a run is created.
 */

export const OperatorSchema = z.enum([
  ">",
  "<",
  ">=",
  "<=",
  "crossesAbove",
  "crossesBelow",
  "between",
]);
export type Operator = z.infer<typeof OperatorSchema>;

export const PriceFieldSchema = z.enum(["open", "high", "low", "close", "volume"]);
export type PriceField = z.infer<typeof PriceFieldSchema>;

export const ParamFieldSchema = z.number().int().min(1).max(1_000);

export const IndicatorRefSchema = z.strictObject({
  ind: z.string().min(1),
  tf: TimeframeSchema.nullish(),
  period: ParamFieldSchema.nullish(),
  fast: ParamFieldSchema.nullish(),
  slow: ParamFieldSchema.nullish(),
  signal: ParamFieldSchema.nullish(),
  deviations: Num.gt(0).max(10).nullish(),
  smoothing: ParamFieldSchema.nullish(),
  component: z.string().min(1).nullish(),
});
export type IndicatorRef = z.infer<typeof IndicatorRefSchema>;

export const PriceRefSchema = z.strictObject({
  price: PriceFieldSchema,
});
export type PriceRef = z.infer<typeof PriceRefSchema>;

export const OperandSchema = z.union([IndicatorRefSchema, PriceRefSchema, Num]);
export type Operand = z.infer<typeof OperandSchema>;

export const LeftOperandSchema = z.union([IndicatorRefSchema, PriceRefSchema]);
export type LeftOperand = z.infer<typeof LeftOperandSchema>;

export interface Condition {
  all?: Condition[] | null;
  any?: Condition[] | null;
  not?: Condition | null;
  left?: LeftOperand | null;
  op?: Operator | null;
  right?: Operand | null;
  upper?: Operand | null;
  lag?: number;
}

const GROUP_KEYS = ["all", "any", "not"] as const;

function checkCondition(value: Condition, ctx: z.RefinementCtx): void {
  const groups = GROUP_KEYS.filter((key) => value[key] !== null && value[key] !== undefined);
  const isComparison = value.left !== null && value.left !== undefined
    ? true
    : value.op !== null && value.op !== undefined;

  if (groups.length > 1) {
    ctx.addIssue({ code: "custom", message: "a condition may use only one of all, any or not" });
  }
  if (groups.length > 0 && isComparison) {
    ctx.addIssue({
      code: "custom",
      message: "a condition is either a group or a comparison, not both",
    });
  }
  if (groups.length === 0 && !isComparison) {
    ctx.addIssue({
      code: "custom",
      message: "a condition needs all, any, not, or a comparison",
    });
  }
  if (groups.length > 0) {
    if (value.upper !== null && value.upper !== undefined) {
      ctx.addIssue({
        code: "custom",
        message: "upper and lag apply to a comparison, not a group",
      });
    }
    if (value.lag !== undefined && value.lag !== 0) {
      ctx.addIssue({
        code: "custom",
        message: "upper and lag apply to a comparison, not a group",
      });
    }
    for (const key of ["all", "any"] as const) {
      const members = value[key];
      if (members !== null && members !== undefined && members.length === 0) {
        ctx.addIssue({ code: "custom", message: `${key} needs at least one condition` });
      }
    }
  }
  if (!isComparison) return;

  if (value.left === null || value.left === undefined) {
    ctx.addIssue({ code: "custom", message: "a comparison needs a left operand" });
  }
  if (value.op === null || value.op === undefined) {
    ctx.addIssue({ code: "custom", message: "a comparison needs an operator" });
    return;
  }
  if (value.op === "between") {
    if (value.right === null || value.right === undefined) {
      ctx.addIssue({
        code: "custom",
        message: "between needs both a lower bound (right) and an upper bound (upper)",
        path: ["right"],
      });
    }
    if (value.upper === null || value.upper === undefined) {
      ctx.addIssue({
        code: "custom",
        message: "between needs both a lower bound (right) and an upper bound (upper)",
        path: ["upper"],
      });
    }
  } else {
    if (value.right === null || value.right === undefined) {
      ctx.addIssue({
        code: "custom",
        message: `${value.op} needs a right operand`,
        path: ["right"],
      });
    }
    if (value.upper !== null && value.upper !== undefined) {
      ctx.addIssue({
        code: "custom",
        message: `${value.op} does not take an upper bound; only between does`,
        path: ["upper"],
      });
    }
  }
}

export const ConditionSchema: z.ZodType<Condition> = z.lazy(
  () =>
    z
      .strictObject({
        all: z.array(ConditionSchema).nullish(),
        any: z.array(ConditionSchema).nullish(),
        not: ConditionSchema.nullish(),
        left: LeftOperandSchema.nullish(),
        op: OperatorSchema.nullish(),
        right: OperandSchema.nullish(),
        upper: OperandSchema.nullish(),
        lag: z.number().int().min(0).max(1_000).default(0),
      })
      .superRefine(checkCondition) as unknown as z.ZodType<Condition>,
);

export const AtrStopSchema = z.strictObject({
  type: z.literal("atr"),
  tf: TimeframeSchema,
  period: ParamFieldSchema.default(14),
  mult: Num.gt(0).max(50),
});
export type AtrStop = z.infer<typeof AtrStopSchema>;

export const PercentStopSchema = z.strictObject({
  type: z.literal("percent"),
  pct: Num.gt(0).max(100),
});
export type PercentStop = z.infer<typeof PercentStopSchema>;

export const RMultipleTargetSchema = z.strictObject({
  type: z.literal("rMultiple"),
  r: Num.gt(0).max(50),
});
export type RMultipleTarget = z.infer<typeof RMultipleTargetSchema>;

export const ExitStopSchema = z.discriminatedUnion("type", [AtrStopSchema, PercentStopSchema]);
export type ExitStop = z.infer<typeof ExitStopSchema>;

export const TargetStopSchema = z.discriminatedUnion("type", [
  AtrStopSchema,
  PercentStopSchema,
  RMultipleTargetSchema,
]);
export type TargetStop = z.infer<typeof TargetStopSchema>;

export const StopsSchema = z.strictObject({
  stopLoss: ExitStopSchema.nullish(),
  takeProfit: TargetStopSchema.nullish(),
  trailing: ExitStopSchema.nullish(),
  maxHoldBars: z.number().int().min(1).max(100_000).nullish(),
});
export type Stops = z.infer<typeof StopsSchema>;

export const RiskPercentSizingSchema = z.strictObject({
  type: z.literal("riskPct"),
  pct: PositiveNum.max(100),
});
export const PercentEquitySizingSchema = z.strictObject({
  type: z.literal("pctEquity"),
  pct: PositiveNum.max(100),
});
export const FixedUsdSizingSchema = z.strictObject({
  type: z.literal("fixedUsd"),
  usd: PositiveNum,
});

export const SizingSchema = z.discriminatedUnion("type", [
  RiskPercentSizingSchema,
  PercentEquitySizingSchema,
  FixedUsdSizingSchema,
]);
export type Sizing = z.infer<typeof SizingSchema>;

const SEMVER = /^\d+\.\d+\.\d+$/;

function collectIndicatorRefs(condition: Condition | null | undefined, found: IndicatorRef[]): void {
  if (!condition) return;
  for (const operand of [condition.left, condition.right, condition.upper]) {
    if (operand !== null && operand !== undefined && typeof operand === "object" && "ind" in operand) {
      found.push(operand);
    }
  }
  for (const group of [condition.all, condition.any]) {
    for (const member of group ?? []) collectIndicatorRefs(member, found);
  }
  collectIndicatorRefs(condition.not, found);
}

function checkStrategy(
  value: {
    version: string;
    baseTimeframe: z.infer<typeof TimeframeSchema>;
    entry: Condition;
    shortEntry?: Condition | null;
    exit?: Condition | null;
    stops: Stops;
    sizing: Sizing;
  },
  ctx: z.RefinementCtx,
): void {
  if (!SEMVER.test(value.version)) {
    ctx.addIssue({
      code: "custom",
      message: `version ${JSON.stringify(value.version)} is not a semantic version, for example 1.0.0`,
      path: ["version"],
    });
  }
  if (value.sizing.type === "riskPct" && !value.stops.stopLoss) {
    ctx.addIssue({
      code: "custom",
      message: "riskPct sizing needs a stop loss: without a stop there is no distance to size the risk against",
      path: ["sizing"],
    });
  }
  if (value.stops.takeProfit?.type === "rMultiple" && !value.stops.stopLoss) {
    ctx.addIssue({
      code: "custom",
      message: "an rMultiple take profit needs a stop loss to define one R of risk",
      path: ["stops", "takeProfit"],
    });
  }

  const refs: IndicatorRef[] = [];
  for (const condition of [value.entry, value.shortEntry, value.exit]) {
    collectIndicatorRefs(condition ?? null, refs);
  }
  for (const ref of refs) {
    const frame = ref.tf ?? value.baseTimeframe;
    if (!resamplesFrom(frame, value.baseTimeframe)) {
      ctx.addIssue({
        code: "custom",
        message: `${ref.ind} uses ${frame}, which cannot be derived from the ${value.baseTimeframe} base timeframe. Use a coarser, evenly divisible timeframe.`,
        path: ["baseTimeframe"],
      });
    }
  }
  for (const [key, stop] of [
    ["stopLoss", value.stops.stopLoss],
    ["trailing", value.stops.trailing],
  ] as const) {
    if (stop?.type === "atr" && !resamplesFrom(stop.tf, value.baseTimeframe)) {
      ctx.addIssue({
        code: "custom",
        message: `a ${stop.tf} ATR stop cannot be derived from the ${value.baseTimeframe} base timeframe`,
        path: ["stops", key],
      });
    }
  }
}

export const StrategySchema = z
  .strictObject({
    schema: z.literal("strategy/v1").default("strategy/v1"),
    name: z.string().min(1).max(120),
    version: z.string().min(1).default("1.0.0"),
    baseTimeframe: TimeframeSchema,
    entry: ConditionSchema,
    /** Real: `Strategy.short_entry` already exists; the spot engine ignores it. */
    shortEntry: ConditionSchema.nullish(),
    exit: ConditionSchema.nullish(),
    stops: StopsSchema.default({}),
    sizing: SizingSchema,
  })
  .superRefine(checkStrategy);
export type Strategy = z.infer<typeof StrategySchema>;

export function formatIssues(error: z.ZodError): FieldError[] {
  const best = new Map<string, string>();
  for (const issue of error.issues) {
    const path = issue.path
      .map((part) => (typeof part === "number" ? `[${part}]` : part))
      .join(".")
      .replace(/\.\[/g, "[");
    const current = best.get(path);
    if (current === undefined) best.set(path, issue.message);
  }
  return [...best].map(([path, message]) => ({ path, message }));
}

/** Percent sizing is a percentage of equity, so the ceiling is a percent. */
export const SizingPercentSchema = PercentNum;
