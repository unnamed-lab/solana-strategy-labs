import { z } from "zod";

import { MarketAssetsSchema, MarketKindSchema } from "@/lib/markets/contracts";
import { marketProxy } from "@/lib/markets/proxy";

export const dynamic = "force-dynamic";
const query = z.object({ kind: MarketKindSchema.default("crypto"), q: z.string().max(100).default(""),
  limit: z.coerce.number().int().min(1).max(100).default(100), offset: z.coerce.number().int().min(0).max(10_000).default(0) });

export async function GET(request: Request): Promise<Response> {
  const parsed = query.safeParse(Object.fromEntries(new URL(request.url).searchParams));
  if (!parsed.success) return Response.json({ error: { code: "bad_request", message: "Choose a valid market and search of at most 100 characters." } }, { status: 400 });
  const value = parsed.data;
  const params = new URLSearchParams({ kind: value.kind, q: value.q, limit: String(value.limit), offset: String(value.offset) });
  return marketProxy(`/api/markets/assets?${params}`, MarketAssetsSchema);
}
