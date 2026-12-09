import { z } from "zod";

import { DEFAULT_TICKET, type TicketState } from "./ticket";

export const LAB_TICKET_KEY = "sl:lab-ticket";

const TicketDraftSchema = z.strictObject({
  name: z.string().max(120),
  market: z.enum(["spot", "margin"]),
  direction: z.enum(["long", "short", "both"]),
  leverage: z.number().finite().min(1).max(40),
  trendTimeframe: z.enum(["15m", "1h", "4h"]),
  fastPeriod: z.number().int().min(1).max(1_000),
  slowPeriod: z.number().int().min(1).max(1_000),
  exitLevel: z.number().finite().min(0).max(100),
  atrMultiple: z.number().finite().positive().max(50),
  targetR: z.number().finite().positive().max(50),
  maxHoldBars: z.number().int().positive().max(100_000),
  riskPct: z.number().finite().positive().max(100),
  maxPositions: z.number().int().positive().max(100),
  dailyLossPct: z.number().finite().positive().max(100),
  maxDrawdownPct: z.number().finite().positive().max(100),
});

export function readTicketDraft(raw: string): TicketState {
  try {
    const parsed = TicketDraftSchema.safeParse(JSON.parse(raw));
    return parsed.success ? parsed.data : DEFAULT_TICKET;
  } catch {
    return DEFAULT_TICKET;
  }
}
