import { NextResponse } from "next/server";
import { ApiClientError, getRunDataset } from "@/lib/api/client";

export const dynamic = "force-dynamic";
export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }): Promise<NextResponse> {
  const { id } = await params;
  try { return NextResponse.json(await getRunDataset(id)); }
  catch (error) {
    return NextResponse.json({ error: { code: error instanceof ApiClientError ? error.code ?? "snapshot_unavailable" : "snapshot_unavailable",
      message: "Exact run candles are unavailable or failed verification. Current cache candles will not be substituted. The persisted metrics and ledger remain available." } },
    { status: error instanceof ApiClientError && error.status >= 400 ? error.status : 503 });
  }
}
