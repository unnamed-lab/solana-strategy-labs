import { NextResponse } from "next/server";

import { SavedStrategyEnvelopeSchema, UpdateSavedStrategySchema } from "@/lib/contract";
import { backendBaseUrl } from "@/lib/api/backend-url";
import { appOrigin, strategyProxyRefusal } from "@/lib/api/strategy-proxy";

export const dynamic = "force-dynamic";

type RouteContext = { params: Promise<{ id: string }> };

async function forward(request: Request, context: RouteContext, method: "GET" | "PATCH" | "DELETE", body?: string) {
  const { id } = await context.params;
  const headers = new Headers({ accept: "application/json" });
  const cookie = request.headers.get("cookie");
  const csrf = request.headers.get("x-strategy-csrf");
  if (cookie) headers.set("cookie", cookie);
  if (csrf) headers.set("x-strategy-csrf", csrf);
  if (method !== "GET") headers.set("origin", appOrigin(request));
  if (body !== undefined) headers.set("content-type", "application/json");
  try {
    const response = await fetch(
      `${backendBaseUrl()}/api/strategies/${encodeURIComponent(id)}${new URL(request.url).search}`,
      { method, headers, ...(body === undefined ? {} : { body }), cache: "no-store" },
    );
    const responseBody: unknown = await response.json().catch(() => null);
    if (!response.ok) return NextResponse.json(responseBody, { status: response.status });
    if (method === "DELETE") return NextResponse.json(responseBody);
    const parsed = SavedStrategyEnvelopeSchema.safeParse(responseBody);
    if (!parsed.success) {
      return NextResponse.json(
        { error: { code: "contract_mismatch", message: "Saved strategy response did not match its contract." } },
        { status: 502 },
      );
    }
    return NextResponse.json(parsed.data);
  } catch {
    return NextResponse.json(
      { error: { code: "backend_unreachable", message: "Saved strategies are temporarily unavailable." } },
      { status: 503 },
    );
  }
}

export function GET(request: Request, context: RouteContext) {
  return forward(request, context, "GET");
}

export async function PATCH(request: Request, context: RouteContext) {
  const refusal = strategyProxyRefusal(request, true);
  if (refusal !== null) return refusal;
  const parsed = UpdateSavedStrategySchema.safeParse(await request.json().catch(() => null));
  if (!parsed.success) {
    return NextResponse.json(
      { error: { code: "invalid_strategy_update", message: "Check the changes and try again." } },
      { status: 422 },
    );
  }
  return forward(request, context, "PATCH", JSON.stringify(parsed.data));
}

export async function DELETE(request: Request, context: RouteContext) {
  const refusal = strategyProxyRefusal(request, true);
  if (refusal !== null) return refusal;
  return forward(request, context, "DELETE");
}
