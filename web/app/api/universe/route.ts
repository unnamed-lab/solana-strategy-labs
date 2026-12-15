import { NextResponse } from "next/server";

import { ApiClientError, getUniverseDiscovery } from "@/lib/api/client";

export const dynamic = "force-dynamic";
export async function GET(request: Request): Promise<NextResponse> {
  const incoming = new URL(request.url).searchParams;
  const dataset = incoming.get("dataset") ?? "top";
  const query = incoming.get("q") ?? "";
  if (!["top", "trending", "new", "search", "catalogue"].includes(dataset) || query.length > 100) {
    return NextResponse.json({ error: { code: "invalid_discovery", message: "Choose a supported pool dataset and a search of at most 100 characters." } }, { status: 400 });
  }
  try {
    return NextResponse.json(await getUniverseDiscovery(new URLSearchParams({ dataset, q: query })), { headers: { "Cache-Control": "no-store" } });
  } catch (error) {
    return NextResponse.json({ error: { code: error instanceof ApiClientError ? error.code ?? "universe_unavailable" : "universe_unavailable",
      message: "Pool discovery could not be read. Retry the data service. No example data has been substituted." } }, { status: 503 });
  }
}
