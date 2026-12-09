import { NextResponse } from "next/server";

import { CreateSavedStrategySchema, SavedStrategiesSchema, SavedStrategyEnvelopeSchema } from "@/lib/contract";
import { strategyProxyRefusal } from "@/lib/api/strategy-proxy";

export const dynamic = "force-dynamic";

const API_BASE_URL = process.env.API_BASE_URL ?? "http://127.0.0.1:8000";

async function forward(request: Request, method: "GET" | "POST", body?: string) {
  const headers = new Headers({ accept: "application/json" });
  const cookie = request.headers.get("cookie");
  if (cookie) headers.set("cookie", cookie);
  if (method === "POST") {
    headers.set("content-type", "application/json");
    headers.set("origin", new URL(request.url).origin);
    const csrf = request.headers.get("x-strategy-csrf");
    if (csrf) headers.set("x-strategy-csrf", csrf);
  }
  try {
    const response = await fetch(`${API_BASE_URL}/api/strategies`, {
      method,
      headers,
      ...(body === undefined ? {} : { body }),
      cache: "no-store",
    });
    const responseBody: unknown = await response.json().catch(() => null);
    if (!response.ok) return NextResponse.json(responseBody, { status: response.status });
    const parsed = (method === "GET" ? SavedStrategiesSchema : SavedStrategyEnvelopeSchema).safeParse(responseBody);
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

export function GET(request: Request) {
  return forward(request, "GET");
}

export async function POST(request: Request) {
  const refusal = strategyProxyRefusal(request, true);
  if (refusal !== null) return refusal;
  const parsed = CreateSavedStrategySchema.safeParse(await request.json().catch(() => null));
  if (!parsed.success) {
    return NextResponse.json(
      { error: { code: "invalid_strategy", message: "Check the strategy document and try again." } },
      { status: 422 },
    );
  }
  return forward(request, "POST", JSON.stringify(parsed.data));
}
