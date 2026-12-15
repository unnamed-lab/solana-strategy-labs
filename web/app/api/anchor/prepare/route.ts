import { NextResponse } from "next/server";

import { backendProxy } from "@/lib/api/backend-proxy";
import { strategyProxyRefusal } from "@/lib/api/strategy-proxy";
import {
  AnchorPrepareRequestSchema,
  AnchorPrepareResponseSchema,
} from "@/lib/contract/api";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const refusal = strategyProxyRefusal(request, true);
  if (refusal !== null) return refusal;
  const parsed = AnchorPrepareRequestSchema.safeParse(await request.json().catch(() => null));
  if (!parsed.success) {
    return NextResponse.json(
      { error: { code: "invalid_request", message: "Check the run and cluster, then try again." } },
      { status: 422 },
    );
  }
  return backendProxy(request, "/api/anchor/prepare", {
    method: "POST",
    body: JSON.stringify(parsed.data),
    schema: AnchorPrepareResponseSchema,
  });
}
