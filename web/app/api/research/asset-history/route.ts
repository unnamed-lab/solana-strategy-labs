import { NextResponse } from "next/server";

import { backendBaseUrl } from "@/lib/api/backend-url";
import { apiMode } from "@/lib/api/client";
import { appOrigin, strategyProxyRefusal } from "@/lib/api/strategy-proxy";
import { ApiErrorSchema } from "@/lib/contract";
import { AssetHistoryRequestSchema, HistoryResponseSchema } from "@/lib/contract/research";

export const dynamic = "force-dynamic";

function error(status: number, message: string): NextResponse {
  return NextResponse.json({ error: { code: "history_unavailable", message } }, { status });
}

export async function POST(request: Request): Promise<NextResponse> {
  const refusal = strategyProxyRefusal(request, true);
  if (refusal) return refusal;
  if (apiMode() !== "live") return error(403, "Example mode cannot import history.");
  const body = AssetHistoryRequestSchema.safeParse(await request.json().catch(() => null));
  if (!body.success) return error(422, "Check the asset, interval and dates.");
  const headers = new Headers({ origin: appOrigin(request), "content-type": "application/json" });
  for (const name of ["cookie", "x-strategy-csrf", "sec-fetch-site"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  try {
    const response = await fetch(`${backendBaseUrl()}/api/research/asset-history`, {
      method: "POST", body: JSON.stringify(body.data), headers, cache: "no-store", signal: AbortSignal.timeout(115_000),
    });
    const payload: unknown = await response.json();
    const result = (response.ok ? HistoryResponseSchema : ApiErrorSchema).safeParse(payload);
    if (result.success && response.ok && !("error" in result.data)
      && result.data.dataset.pool_id === `coin:${body.data.coin_id}`
      && result.data.dataset.timeframe === body.data.timeframe) {
      return NextResponse.json(result.data, { status: response.status });
    }
    if (result.success && !response.ok) return NextResponse.json(result.data, { status: response.status });
    return error(502, "The history response could not be verified. Retry the load.");
  } catch {
    return error(503, "The history service did not respond. Retry or select a shorter period.");
  }
}
