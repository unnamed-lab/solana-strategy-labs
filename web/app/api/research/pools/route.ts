import { NextResponse } from "next/server";
import { ApiClientError, getResearchPools } from "@/lib/api/client";

export const dynamic = "force-dynamic";
export async function GET(request: Request): Promise<NextResponse> {
  const params = new URL(request.url).searchParams;
  const query = new URLSearchParams();
  for (const key of ["q", "timeframe", "min_liquidity_usd_seen", "min_volume_h24_usd_seen", "min_candles", "min_history_days", "pool_age", "verified_only", "limit", "offset"]) {
    const value = params.get(key);
    if (value !== null) query.set(key, value);
  }
  try { return NextResponse.json(await getResearchPools(query)); }
  catch (error) {
    return NextResponse.json({ error: { code: error instanceof ApiClientError ? error.code ?? "research_unavailable" : "research_unavailable",
      message: error instanceof ApiClientError ? error.message : "Market research is unavailable. Retry." } },
    { status: error instanceof ApiClientError && error.status >= 400 ? error.status : 503 });
  }
}
