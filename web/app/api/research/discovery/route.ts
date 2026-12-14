import { NextResponse } from "next/server";

import { apiMode } from "@/lib/api/client";
import { appOrigin, strategyProxyRefusal } from "@/lib/api/strategy-proxy";
import { ApiErrorSchema } from "@/lib/contract";
import { DiscoveryRequestSchema, DiscoveryResponseSchema } from "@/lib/contract/research";

export const dynamic = "force-dynamic";

function error(status: number, code: string, message: string): NextResponse {
  return NextResponse.json({ error: { code, message } }, { status });
}

export async function POST(request: Request): Promise<NextResponse> {
  const refusal = strategyProxyRefusal(request, true);
  if (refusal) return refusal;
  if (apiMode() !== "live") return error(403, "discovery_offline", "Example mode cannot discover pools.");
  const body = DiscoveryRequestSchema.safeParse(await request.json().catch(() => null));
  if (!body.success) return error(422, "invalid_search", "Enter up to 100 characters and choose a valid page.");
  const headers = new Headers({ origin: appOrigin(request), "content-type": "application/json" });
  for (const name of ["cookie", "x-strategy-csrf", "sec-fetch-site"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  try {
    const base = process.env.API_BASE_URL ?? "http://127.0.0.1:8000";
    const response = await fetch(`${base}/api/research/discovery`, {
      method: "POST", headers, body: JSON.stringify(body.data), cache: "no-store",
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(30_000)]),
    });
    if (response.status === 404 || response.status === 405) {
      return error(403, "discovery_unsupported", "This workspace only supports cached pool search.");
    }
    const payload: unknown = await response.json();
    if (!response.ok) {
      const failure = ApiErrorSchema.safeParse(payload);
      if (failure.success) return NextResponse.json(failure.data, { status: response.status });
    } else {
      const result = DiscoveryResponseSchema.safeParse(payload);
      if (result.success && result.data.q === body.data.q && result.data.page === body.data.page) {
        return NextResponse.json(result.data);
      }
    }
    return error(502, "invalid_discovery", "Could not verify these results. Retry the search.");
  } catch {
    return error(503, "discovery_failed", "Discovery did not respond. Retry or use cached pools.");
  }
}
