import type { Trade } from "@/lib/contract";

/**
 * A price level the chart can draw for one executed trade.
 *
 * Only levels the engine actually recorded are returned. The engine stores no
 * planned take profit, so a target exists only when the trade exited at one:
 * the fill price is then the target. A liquidation is drawn at the price the
 * fill happened, never at a theoretical level.
 */
export type TradeLevelKey = "entry" | "stop" | "target" | "liquidation";

export interface TradeLevel {
  key: TradeLevelKey;
  label: string;
  price: number;
}

export function tradeLevels(trade: Trade): TradeLevel[] {
  const levels: TradeLevel[] = [
    { key: "entry", label: "Entry", price: trade.entry_price },
  ];

  if (trade.stop_price !== null) {
    levels.push({ key: "stop", label: "Stop", price: trade.stop_price });
  }

  if (trade.exit_reason === "takeProfit") {
    levels.push({ key: "target", label: "Target", price: trade.exit_price });
  }

  if (trade.exit_reason === "liquidation") {
    levels.push({ key: "liquidation", label: "Liquidation", price: trade.exit_price });
  }

  return levels;
}

/** The newest executed trade, which is the one the chart annotates by default. */
export function latestTrade(trades: readonly Trade[]): Trade | null {
  if (trades.length === 0) return null;
  return trades.reduce((latest, trade) => (trade.exit_ts >= latest.exit_ts ? trade : latest));
}
