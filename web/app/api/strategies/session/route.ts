import { NextResponse } from "next/server";

import { StrategySessionSchema } from "@/lib/contract";
import { backendBaseUrl } from "@/lib/api/backend-url";
import { appOrigin, strategyProxyRefusal } from "@/lib/api/strategy-proxy";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const refusal = strategyProxyRefusal(request, false);
  if (refusal !== null) return refusal;
  try {
    const response = await fetch(`${backendBaseUrl()}/api/strategies/session`, {
      headers: {
        accept: "application/json",
        origin: appOrigin(request),
        ...(request.headers.get("cookie") ? { cookie: request.headers.get("cookie")! } : {}),
      },
      cache: "no-store",
    });
    const body: unknown = await response.json().catch(() => null);
    if (!response.ok) return NextResponse.json(body, { status: response.status });
    const parsed = StrategySessionSchema.safeParse(body);
    if (!parsed.success) {
      return NextResponse.json(
        { error: { code: "contract_mismatch", message: "Strategy session response did not match its contract." } },
        { status: 502 },
      );
    }
    const result = NextResponse.json(parsed.data);
    const setCookie = response.headers.get("set-cookie");
    if (setCookie) result.headers.set("set-cookie", setCookie);
    return result;
  } catch {
    return NextResponse.json(
      { error: { code: "backend_unreachable", message: "Saved strategies are temporarily unavailable." } },
      { status: 503 },
    );
  }
}
