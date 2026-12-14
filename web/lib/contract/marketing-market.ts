import { z } from "zod";

import { EpochSecondsSchema, PositiveNum } from "./primitives";

export const MarketingMarketContextSchema = z.discriminatedUnion("status", [
  z.strictObject({ status: z.literal("unavailable"), reason: z.enum(["not_cached", "service_unavailable", "fixture_mode"]) }),
  z.strictObject({
    status: z.literal("ready"),
    pair: z.literal("SOL/USDC"),
    dex: z.string().nullable(),
    pool_id: z.string().min(1),
    timeframe: z.literal("1h"),
    provider: z.literal("coingecko"),
    currency: z.literal("usd"),
    provenance: z.string().min(1),
    retrieved_at: EpochSecondsSchema.nullable(),
    candles: z.array(z.strictObject({
      ts: EpochSecondsSchema,
      o: PositiveNum,
      h: PositiveNum,
      l: PositiveNum,
      c: PositiveNum,
      v: z.number().nonnegative().nullable(),
      flags: z.number().int().nonnegative(),
    })).min(2).max(96),
  }),
]);
export type MarketingMarketContext = z.infer<typeof MarketingMarketContextSchema>;
