import { NextResponse } from "next/server";

import { ApiClientError, getUniversePool } from "@/lib/api/client";

export const dynamic = "force-dynamic";
export async function GET(_request: Request, { params }: { params: Promise<{ poolId: string }> }): Promise<NextResponse> {
  const { poolId } = await params;
  if (!/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(poolId)) {
    return NextResponse.json({ error: { code: "invalid_pool", message: "Choose a valid Solana pool address." } }, { status: 400 });
  }
  try {
    const detail = await getUniversePool(poolId);
    if (detail.pool.pool_id !== poolId) throw new Error("Pool identity mismatch");
    return NextResponse.json(detail, { headers: { "Cache-Control": "no-store" } });
  } catch (error) {
    const missing = error instanceof ApiClientError && error.status === 404;
    return NextResponse.json({ error: { code: missing ? "pool_unavailable" : "universe_unavailable",
      message: missing ? "This pool has no imported market snapshot. No other pool has been substituted." : "Selected pool data could not be read. Retry." } }, { status: missing ? 404 : 503 });
  }
}
