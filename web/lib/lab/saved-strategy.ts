import {
  StrategySchema,
  formatIssues,
  type FieldError,
  type Strategy,
} from "@/lib/contract";
import { DEFAULT_TICKET, type TicketState } from "@/lib/lab/ticket";

export type StrategyDocumentResult =
  | { success: true; data: Strategy }
  | { success: false; message: string; fields: FieldError[] };

export const EMPTY_SAVED_STRATEGY: Strategy = {
  schema: "strategy/v1",
  name: "Saved strategy",
  version: "1.0.0",
  baseTimeframe: "15m",
  entry: { left: { price: "close" }, op: ">", right: { price: "open" } },
  shortEntry: null,
  exit: null,
  stops: { stopLoss: null, takeProfit: null, trailing: null, maxHoldBars: null },
  sizing: { type: "fixedUsd", usd: 1 },
};

export function parseStrategyDocument(text: string): StrategyDocumentResult {
  let raw: unknown;
  try {
    raw = JSON.parse(text);
  } catch (error) {
    const detail = error instanceof SyntaxError ? error.message : "Invalid JSON";
    return {
      success: false,
      message: `The rule document is not valid JSON: ${detail}`,
      fields: [{ path: "", message: detail }],
    };
  }

  const parsed = StrategySchema.safeParse(raw);
  if (!parsed.success) {
    const fields = formatIssues(parsed.error);
    return {
      success: false,
      message: "The rule document does not match strategy/v1. Fix the listed fields and try again.",
      fields,
    };
  }

  return { success: true, data: parsed.data };
}

/**
 * A saved DSL describes rules, not account settings. Use a deliberate, visible
 * account policy instead of silently inheriting the unrelated ticket draft.
 */
export function savedStrategyAccountState(strategy: Strategy): TicketState {
  const hasShortEntry = strategy.shortEntry !== null && strategy.shortEntry !== undefined;
  return {
    ...DEFAULT_TICKET,
    market: hasShortEntry ? "margin" : "spot",
    direction: hasShortEntry ? "both" : "long",
    leverage: hasShortEntry ? DEFAULT_TICKET.leverage : 1,
  };
}
