import { NextResponse } from "next/server";

import { backendProxy } from "@/lib/api/backend-proxy";
import { strategyProxyRefusal } from "@/lib/api/strategy-proxy";
import {
  AnchorConfirmRequestSchema,
  AnchorConfirmResponseSchema,
} from "@/lib/contract/api";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const refusal = strategyProxyRefusal(request, true);
  if (refusal !== null) return refusal;
  const parsed = AnchorConfirmRequestSchema.safeParse(await request.json().catch(() => null));
  if (!parsed.success) {
    return NextResponse.json(
      { error: { code: "invalid_request", message: "Check the signature and cluster, then try again." } },
      { status: 422 },
    );
  }
  return backendProxy(request, "/api/anchor/confirm", {
    method: "POST",
    body: JSON.stringify(parsed.data),
    schema: AnchorConfirmResponseSchema,
  });
}
