import "server-only";

import { NextResponse } from "next/server";
import { z } from "zod";

import { backendBaseUrl } from "@/lib/api/backend-url";
import { appOrigin } from "@/lib/api/strategy-proxy";
import { ApiErrorSchema } from "@/lib/contract";

function unavailable(message: string, status = 503): NextResponse {
  return NextResponse.json(
    { error: { code: "modellab_unavailable", message } },
    { status },
  );
}

function forwardHeaders(request: Request, withBody: boolean): Headers {
  const headers = new Headers({ accept: "application/json", origin: appOrigin(request) });
  if (withBody) headers.set("content-type", "application/json");
  for (const name of ["cookie", "x-strategy-csrf", "sec-fetch-site"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  return headers;
}

async function handle<T>(
  request: Request,
  path: string,
  init: RequestInit,
  schema: z.ZodType<T>,
): Promise<NextResponse> {
  try {
    const response = await fetch(`${backendBaseUrl()}${path}`, {
      ...init,
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(30_000)]),
    });
    const payload: unknown = await response.json().catch(() => null);
    if (!response.ok) {
      const failure = ApiErrorSchema.safeParse(payload);
      if (failure.success) return NextResponse.json(failure.data, { status: response.status });
      return unavailable("Model Lab could not complete that request. Retry in a moment.", 502);
    }
    const parsed = schema.safeParse(payload);
    if (!parsed.success) {
      return unavailable("Model Lab returned data this page cannot read. Retry in a moment.", 502);
    }
    return NextResponse.json(parsed.data, { headers: { "cache-control": "no-store" } });
  } catch {
    return unavailable("The Model Lab service could not be reached. Start the API and retry.");
  }
}

export function modellabGet<T>(
  request: Request,
  path: string,
  schema: z.ZodType<T>,
): Promise<NextResponse> {
  return handle(request, path, { method: "GET", headers: forwardHeaders(request, false) }, schema);
}

export function modellabPost<T>(
  request: Request,
  path: string,
  body: unknown,
  schema: z.ZodType<T>,
): Promise<NextResponse> {
  return handle(
    request,
    path,
    { method: "POST", headers: forwardHeaders(request, true), body: JSON.stringify(body) },
    schema,
  );
}
