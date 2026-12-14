import { NextResponse } from "next/server";

import { backendProxy } from "@/lib/api/backend-proxy";
import { strategyProxyRefusal } from "@/lib/api/strategy-proxy";
import {
  ForwardControlRequestSchema,
  ForwardReceiptSchema,
} from "@/lib/contract/forward-paper";

export const dynamic = "force-dynamic";

type Context = { params: Promise<{ id: string }> };

export async function POST(request: Request, { params }: Context) {
  const refusal = strategyProxyRefusal(request, true);
  if (refusal !== null) return refusal;
  const parsed = ForwardControlRequestSchema.safeParse(await request.json().catch(() => null));
  if (!parsed.success) {
    return NextResponse.json(
      { error: { code: "invalid_request", message: "Choose an action and reload the session revision." } },
      { status: 422 },
    );
  }
  const { id } = await params;
  return backendProxy(request, `/api/paper/forward-sessions/${encodeURIComponent(id)}/controls`, {
    method: "POST",
    body: JSON.stringify(parsed.data),
    schema: ForwardReceiptSchema,
  });
}
