import { describe, expect, it } from "vitest";

import type { Trade } from "@/lib/contract";
import { latestTrade, tradeLevels } from "@/lib/lab/annotations";

function trade(overrides: Partial<Trade> = {}): Trade {
  return {
    pool_id: "solana-pool",
    entry_ts: 1_767_225_600,
    exit_ts: 1_767_229_200,
    entry_price: 1.36,
    exit_price: 1.42,
    quantity: 100,
    entry_notional_usd: 136,
    exit_notional_usd: 142,
    fees_usd: 0.4,
    slippage_usd: 0.1,
    pnl_usd: 5.5,
    exit_reason: "signal",
    bars_held: 4,
    entry_index: 10,
    exit_index: 14,
    stop_price: 1.31,
    planned_risk_usd: 5,
    planned_notional_usd: 136,
    filled_fraction: 1,
    participation_exceeded_usd: 0,
    gap_loss_usd: 0,
    side: "long",
    financing_usd: 0,
    ...overrides,
  };
}

describe("tradeLevels", () => {
  it("draws the entry and the recorded stop", () => {
    // #given a trade with a stop
    // #when its levels are read
    const levels = tradeLevels(trade());

    // #then entry and stop are present at the engine's prices
    expect(levels).toEqual([
      { key: "entry", label: "Entry", price: 1.36 },
      { key: "stop", label: "Stop", price: 1.31 },
    ]);
  });

  it("draws no target when the trade did not exit at take profit", () => {
    // #given a signal exit
    // #when its levels are read
    const levels = tradeLevels(trade({ exit_reason: "signal" }));

    // #then no target is invented
    expect(levels.some((level) => level.key === "target")).toBe(false);
  });

  it("draws the take profit at the fill price when it was hit", () => {
    // #given a trade that exited at its take profit
    // #when its levels are read
    const levels = tradeLevels(trade({ exit_reason: "takeProfit", exit_price: 1.45 }));

    // #then the target is the price the engine actually filled
    expect(levels).toContainEqual({ key: "target", label: "Target", price: 1.45 });
  });

  it("draws a liquidation at the executed fill, not a theoretical level", () => {
    // #given a liquidated trade
    // #when its levels are read
    const levels = tradeLevels(
      trade({ exit_reason: "liquidation", exit_price: 1.2, stop_price: null }),
    );

    // #then the liquidation line uses the fill price
    expect(levels).toEqual([
      { key: "entry", label: "Entry", price: 1.36 },
      { key: "liquidation", label: "Liquidation", price: 1.2 },
    ]);
  });

  it("omits a null stop", () => {
    // #given a trade the engine sized without a stop
    // #when its levels are read
    const levels = tradeLevels(trade({ stop_price: null }));

    // #then only the entry remains
    expect(levels).toHaveLength(1);
  });
});

describe("latestTrade", () => {
  it("returns the trade that exited last", () => {
    // #given trades listed out of order
    const first = trade({ entry_ts: 10, exit_ts: 20 });
    const last = trade({ entry_ts: 30, exit_ts: 40 });

    // #when the latest is requested
    // #then the one with the newest exit wins
    expect(latestTrade([last, first])).toBe(last);
  });

  it("returns null for an empty run", () => {
    // #given no trades
    // #when the latest is requested
    // #then there is nothing to annotate
    expect(latestTrade([])).toBeNull();
  });
});
