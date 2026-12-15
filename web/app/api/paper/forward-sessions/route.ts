import { NextResponse } from "next/server";

import { backendProxy } from "@/lib/api/backend-proxy";
import { strategyProxyRefusal } from "@/lib/api/strategy-proxy";
import {
  ForwardReceiptSchema,
  ForwardSessionsResponseSchema,
  ForwardStartRequestSchema,
} from "@/lib/contract/forward-paper";

export const dynamic = "force-dynamic";

export function GET(request: Request) {
  const limit = new URL(request.url).searchParams.get("limit") ?? "20";
  const parsed = Number.parseInt(limit, 10);
  const bounded = Number.isFinite(parsed) ? Math.min(100, Math.max(1, parsed)) : 20;
  return backendProxy(request, `/api/paper/forward-sessions?limit=${bounded}`, {
    method: "GET",
    schema: ForwardSessionsResponseSchema,
  });
}

export async function POST(request: Request) {
  const refusal = strategyProxyRefusal(request, true);
  if (refusal !== null) return refusal;
  const parsed = ForwardStartRequestSchema.safeParse(await request.json().catch(() => null));
  if (!parsed.success) {
    return NextResponse.json(
      { error: { code: "invalid_request", message: "Check the saved strategy, pool and equity, then try again." } },
      { status: 422 },
    );
  }
  return backendProxy(request, "/api/paper/forward-sessions", {
    method: "POST",
    body: JSON.stringify(parsed.data),
    schema: ForwardReceiptSchema,
  });
}
