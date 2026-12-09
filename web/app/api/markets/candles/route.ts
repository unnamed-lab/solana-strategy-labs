import { z } from "zod";

import { MarketCandlesSchema, MarketTimeframeSchema } from "@/lib/markets/contracts";
import { marketProxy } from "@/lib/markets/proxy";

export const dynamic = "force-dynamic";
const query = z.object({ asset_id: z.string().min(1).max(256), timeframe: MarketTimeframeSchema.default("1d"),
  before: z.coerce.number().int().positive().max(4_102_444_800).optional(),
  limit: z.coerce.number().int().min(1).max(1000).default(400) });

export async function GET(request: Request): Promise<Response> {
  const parsed = query.safeParse(Object.fromEntries(new URL(request.url).searchParams));
  if (!parsed.success) return Response.json({ error: { code: "bad_request", message: "Choose a supported instrument, interval and historical cursor." } }, { status: 400 });
  const value = parsed.data;
  const params = new URLSearchParams({ asset_id: value.asset_id, timeframe: value.timeframe, limit: String(value.limit) });
  if (value.before !== undefined) params.set("before", String(value.before));
  return marketProxy(`/api/markets/candles?${params}`, MarketCandlesSchema);
}
