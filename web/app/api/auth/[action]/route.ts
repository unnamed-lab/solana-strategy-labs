import { NextResponse } from "next/server";
import type { ZodType } from "zod";

import { backendBaseUrl } from "@/lib/api/backend-url";
import { appOrigin, strategyProxyRefusal } from "@/lib/api/strategy-proxy";
import {
  AccessSchema, NonceRequestSchema, NonceResponseSchema, SessionResponseSchema,
  SignInVerifyRequestSchema, SignInVerifyResponseSchema,
} from "@/lib/contract/api";

type Context = { params: Promise<{ action: string }> };
const operations = new Map<string, ZodType>([
  ["POST nonce", NonceResponseSchema], ["POST verify", SignInVerifyResponseSchema],
  ["GET access", AccessSchema], ["GET session", SessionResponseSchema],
  ["DELETE session", SessionResponseSchema],
]);

async function relay(request: Request, { params }: Context): Promise<NextResponse> {
  const { action } = await params;
  const { method } = request;
  const refusal = strategyProxyRefusal(request, method !== "GET");
  if (refusal) return refusal;
  const contract = operations.get(`${method} ${action}`);
  if (!contract) return NextResponse.json({ error: "Unknown account action" }, { status: 404 });
  let body: string | undefined;
  if (method === "POST") {
    if (Number(request.headers.get("content-length")) > 8192) return new NextResponse(null, { status: 413 });
    const input = action === "nonce" ? NonceRequestSchema : SignInVerifyRequestSchema;
    const parsed = input.safeParse(await request.json().catch(() => null));
    if (!parsed.success) return NextResponse.json({ error: "Invalid sign-in request" }, { status: 422 });
    body = JSON.stringify(parsed.data);
  }
  const headers = new Headers({ "content-type": "application/json", origin: appOrigin(request) });
  const session = request.headers.get("cookie")?.split(/;\s*/).find(value => value.startsWith("sslab_session="));
  if (session) headers.set("cookie", session);
  const csrf = request.headers.get("x-strategy-csrf");
  if (csrf) headers.set("x-strategy-csrf", csrf);
  try {
    const upstream = await fetch(`${backendBaseUrl()}/api/auth/${action}`, {
      method, headers, body, cache: "no-store", redirect: "error", signal: AbortSignal.timeout(8000),
    });
    const output = new Headers({ "cache-control": "private, no-store" });
    const retry = upstream.headers.get("retry-after");
    if (retry) output.set("retry-after", retry);
    if (!upstream.ok) return NextResponse.json({ error: "Account request refused" }, { status: upstream.status, headers: output });
    const data = contract.parse(await upstream.json());
    const cookie = upstream.headers.get("set-cookie");
    if (cookie?.startsWith("sslab_session=")) output.set("set-cookie", cookie);
    return NextResponse.json(data, { headers: output });
  } catch {
    return NextResponse.json({ error: "Account service unavailable" }, { status: 503 });
  }
}

export { relay as GET, relay as POST, relay as DELETE };
