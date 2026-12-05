import { describe, expect, it } from "vitest";

import { CreateRunRequestSchema, StrategySchema, formatIssues } from "@/lib/contract";

/**
 * The rule DSL is the contract between the builder and the engine, so its
 * failures have to arrive with the field path the user must fix.
 *
 * The document is camelCase on purpose: it mirrors the Python DSL. Everything
 * else on the wire is snake_case.
 */

const VALID = {
  name: "EMA trend",
  version: "1.0.0",
  baseTimeframe: "15m",
  entry: {
    left: { ind: "ema", tf: "1h", period: 20 },
    op: ">",
    right: { ind: "ema", tf: "1h", period: 50 },
  },
  stops: {
    stopLoss: { type: "atr", tf: "15m", period: 14, mult: 2 },
    takeProfit: { type: "rMultiple", r: 2 },
  },
  sizing: { type: "riskPct", pct: 1 },
} as const;

function issuesOf(value: unknown) {
  const parsed = StrategySchema.safeParse(value);
  expect(parsed.success).toBe(false);
  return parsed.success ? [] : formatIssues(parsed.error);
}

describe("StrategySchema", () => {
  it("accepts a document the engine can compile", () => {
    // #given a strategy with a resampleable timeframe and a stop to size against
    // #when it is parsed
    const parsed = StrategySchema.parse(VALID);

    // #then the schema defaults are filled and the shape is unchanged
    expect(parsed.schema).toBe("strategy/v1");
    expect(parsed.baseTimeframe).toBe("15m");
    expect(parsed.stops.stopLoss?.type).toBe("atr");
  });

  it("rejects an unknown field instead of dropping it", () => {
    // #given a typo the engine would silently ignore
    // #when it is parsed
    const issues = issuesOf({ ...VALID, stopLoss: { type: "atr" } });

    // #then the extra key is reported
    expect(issues.some((issue) => issue.message.toLowerCase().includes("unrecognized"))).toBe(true);
  });

  it("reports a bad operator on the comparison that holds it", () => {
    // #given an operator the engine does not implement
    const bad = { ...VALID, entry: { left: { price: "close" }, op: "=>", right: 30 } };

    // #when it is parsed
    const issues = issuesOf(bad);

    // #then the path points at the operator, not at the document
    expect(issues.some((issue) => issue.path === "entry.op")).toBe(true);
  });

  it("rejects a base timeframe the feed does not offer", () => {
    // #given a timeframe outside the enum
    const bad = { ...VALID, baseTimeframe: "2m" };

    // #when it is parsed
    const issues = issuesOf(bad);

    // #then the base timeframe is named
    expect(issues.some((issue) => issue.path === "baseTimeframe")).toBe(true);
  });

  it("refuses risk sizing without a stop to measure the risk against", () => {
    // #given risk-percent sizing and no stop loss
    const bad = { ...VALID, stops: {} };

    // #when it is parsed
    const issues = issuesOf(bad);

    // #then the sizing field explains why
    const issue = issues.find((candidate) => candidate.path === "sizing");
    expect(issue?.message).toContain("needs a stop loss");
  });

  it("refuses an operand finer than the base timeframe", () => {
    // #given a 15m operand on an hourly base
    const bad = {
      ...VALID,
      baseTimeframe: "1h",
      entry: { left: { ind: "rsi", tf: "15m", period: 14 }, op: ">", right: 70 },
    };

    // #when it is parsed
    const issues = issuesOf(bad);

    // #then the base timeframe is named with the offending operand
    const issue = issues.find((candidate) => candidate.path === "baseTimeframe");
    expect(issue?.message).toContain("cannot be derived");
  });

  it("numbers members of a group so the builder can highlight the row", () => {
    // #given the second member of an all group is invalid
    const bad = {
      ...VALID,
      entry: {
        all: [
          { left: { price: "close" }, op: ">", right: 1 },
          { left: { price: "close" }, op: "~", right: 2 },
        ],
      },
    };

    // #when it is parsed
    const issues = issuesOf(bad);

    // #then the path indexes into the group
    expect(issues.some((issue) => issue.path === "entry.all[1].op")).toBe(true);
  });

  it("accepts a short entry group", () => {
    // #given a both-directions strategy
    const parsed = StrategySchema.parse({
      ...VALID,
      shortEntry: {
        left: { ind: "ema", tf: "1h", period: 20 },
        op: "<",
        right: { ind: "ema", tf: "1h", period: 50 },
      },
    });

    // #when it is parsed
    // #then the short group survives
    expect(parsed.shortEntry).not.toBeUndefined();
  });
});

describe("CreateRunRequestSchema", () => {
  it("requires a short entry group when the direction allows shorts", () => {
    // #given a short run request without a short entry
    const parsed = CreateRunRequestSchema.safeParse({
      strategy: VALID,
      direction: "short",
      pool_ids: ["solana_pool"],
    });

    // #when it is parsed
    // #then it is refused with a message the ticket can show
    expect(parsed.success).toBe(false);
    if (!parsed.success) {
      expect(formatIssues(parsed.error)[0]?.message).toContain("short entry group");
    }
  });

  it("accepts a short run once the short entry exists", () => {
    // #given a short entry group and a short direction
    const parsed = CreateRunRequestSchema.parse({
      strategy: {
        ...VALID,
        shortEntry: { left: { price: "close" }, op: "<", right: 1 },
      },
      direction: "short",
      leverage: 3,
      pool_ids: ["solana_pool"],
    });

    // #when it is parsed
    // #then the direction and leverage are carried to the run
    expect(parsed.direction).toBe("short");
    expect(parsed.leverage).toBe(3);
  });

  it("refuses a universe and a pool list at the same time", () => {
    // #given both selectors
    const parsed = CreateRunRequestSchema.safeParse({
      strategy: VALID,
      universe_id: "universe",
      pool_ids: ["solana_pool"],
    });

    // #when it is parsed
    // #then the ambiguity is refused
    expect(parsed.success).toBe(false);
  });

  it("caps leverage at the contract ceiling", () => {
    // #given more leverage than the risk engine allows
    const parsed = CreateRunRequestSchema.safeParse({
      strategy: VALID,
      leverage: 41,
      pool_ids: ["solana_pool"],
    });

    // #when it is parsed
    // #then the request is refused
    expect(parsed.success).toBe(false);
  });
});
