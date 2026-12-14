import { NextResponse } from "next/server";
import type { ZodType } from "zod";

import { appOrigin, strategyProxyRefusal } from "./strategy-proxy";

const API_BASE_URL = process.env.API_BASE_URL ?? "http://127.0.0.1:8000";

/**
 * Same-origin relay for the private paper and anchor APIs. Only the session
 * cookie, the strategy CSRF token and an idempotency key cross the proxy;
 * every response is validated against its contract before it reaches a
 * component, and backend refusals keep their status and error shape.
 */
export async function backendProxy(
  request: Request,
  backendPath: string,
  options: { method: "GET" | "POST"; body?: string; schema: ZodType },
): Promise<NextResponse> {
  const refusal = strategyProxyRefusal(request, options.method !== "GET");
  if (refusal !== null) return refusal;
  const headers = new Headers({ accept: "application/json" });
  const cookie = request.headers.get("cookie");
  if (cookie) headers.set("cookie", cookie);
  if (options.method === "POST") {
    headers.set("content-type", "application/json");
    headers.set("origin", appOrigin(request));
    const csrf = request.headers.get("x-strategy-csrf");
    if (csrf) headers.set("x-strategy-csrf", csrf);
    const key = request.headers.get("idempotency-key");
    if (key) headers.set("idempotency-key", key);
  }
  try {
    const response = await fetch(`${API_BASE_URL}${backendPath}`, {
      method: options.method,
      headers,
      ...(options.body === undefined ? {} : { body: options.body }),
      cache: "no-store",
      signal: AbortSignal.timeout(55_000),
    });
    const responseBody: unknown = await response.json().catch(() => null);
    if (!response.ok) {
      return NextResponse.json(
        responseBody ?? {
          error: { code: "backend_refused", message: "The request was refused." },
        },
        { status: response.status },
      );
    }
    const parsed = options.schema.safeParse(responseBody);
    if (!parsed.success) {
      return NextResponse.json(
        {
          error: {
            code: "contract_mismatch",
            message: "Service response did not match its contract.",
          },
        },
        { status: 502 },
      );
    }
    return NextResponse.json(parsed.data);
  } catch {
    return NextResponse.json(
      { error: { code: "backend_unreachable", message: "The service is temporarily unavailable." } },
      { status: 503 },
    );
  }
}
