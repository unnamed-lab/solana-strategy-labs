import { NextResponse } from "next/server";
import { z } from "zod";

import { backendBaseUrl } from "@/lib/api/backend-url";
import { apiMode } from "@/lib/api/client";
import { appOrigin, strategyProxyRefusal } from "@/lib/api/strategy-proxy";
import { ApiErrorSchema } from "@/lib/contract";
import { AssetSearchResponseSchema } from "@/lib/markets/contracts";

export const dynamic = "force-dynamic";

const SearchRequestSchema = z.strictObject({ q: z.string().trim().min(1).max(100) });

function error(status: number, code: string, message: string): NextResponse {
  return NextResponse.json({ error: { code, message } }, { status });
}

export async function POST(request: Request): Promise<NextResponse> {
  const refusal = strategyProxyRefusal(request, true);
  if (refusal) return refusal;
  if (apiMode() !== "live") return error(403, "asset_search_offline", "Example mode cannot search live assets.");
  const body = SearchRequestSchema.safeParse(await request.json().catch(() => null));
  if (!body.success) return error(422, "invalid_search", "Enter 1 to 100 characters.");
  const headers = new Headers({ origin: appOrigin(request), "content-type": "application/json" });
  for (const name of ["cookie", "x-strategy-csrf", "sec-fetch-site"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  try {
    const response = await fetch(`${backendBaseUrl()}/api/markets/search`, {
      method: "POST", headers, body: JSON.stringify(body.data), cache: "no-store",
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(30_000)]),
    });
    if (response.status === 404 || response.status === 405) {
      return error(403, "asset_search_unsupported", "This workspace only supports the cached asset catalogue.");
    }
    const payload: unknown = await response.json();
    if (!response.ok) {
      const failure = ApiErrorSchema.safeParse(payload);
      if (failure.success) return NextResponse.json(failure.data, { status: response.status });
    } else {
      const result = AssetSearchResponseSchema.safeParse(payload);
      if (result.success && result.data.q === body.data.q) return NextResponse.json(result.data);
    }
    return error(502, "invalid_search", "Could not verify these results. Retry the search.");
  } catch {
    return error(503, "asset_search_failed", "Asset search did not respond. Retry or use the cached catalogue.");
  }
}
