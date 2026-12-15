import { NextResponse } from "next/server";
import { ApiClientError, getDataset } from "@/lib/api/client";

export const dynamic = "force-dynamic";

export async function GET(request: Request): Promise<NextResponse> {
  const params = new URL(request.url).searchParams;
  const pool = params.get("pool");
  if (!pool || !/^(?:[a-zA-Z0-9_-]{1,128}|coin:[a-z0-9-]{1,128})$/.test(pool)) {
    return NextResponse.json({ error: { code: "invalid_pool", message: "Choose a Solana pool or asset first." } }, { status: 400 });
  }
  const query = new URLSearchParams();
  for (const key of ["timeframe", "months", "start", "end"]) {
    const value = params.get(key);
    if (value !== null) query.set(key, value);
  }
  for (const study of params.getAll("studies").slice(0, 12)) query.append("studies", study);
  try {
    return NextResponse.json(await getDataset(pool, query));
  } catch (error) {
    return NextResponse.json({ error: {
      code: error instanceof ApiClientError ? error.code : "dataset_unavailable",
      message: error instanceof ApiClientError && error.status >= 400 && error.status < 500 ? error.message : "Historical data could not be checked. Your settings are unchanged. Retry in a moment.",
    } }, { status: error instanceof ApiClientError && error.status >= 400 && error.status <= 599 ? error.status : 503 });
  }
}
