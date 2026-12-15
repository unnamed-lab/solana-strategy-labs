import "server-only";

import { z } from "zod";

import { backendBaseUrl } from "@/lib/api/backend-url";

export async function marketProxy<T>(route: string, schema: z.ZodType<T>): Promise<Response> {
  try {
    const response = await fetch(`${backendBaseUrl()}${route}`, {
      cache: "no-store", redirect: "error", signal: AbortSignal.timeout(10_000),
      headers: { accept: "application/json" },
    });
    if (!response.ok) return Response.json({ error: { code: "markets_unavailable", message: "Market data is unavailable. Retry or check the data service." } }, { status: response.status });
    const parsed = schema.safeParse(await response.json());
    if (!parsed.success) throw new Error("Invalid market contract");
    return Response.json(parsed.data, { headers: { "cache-control": "no-store" } });
  } catch {
    return Response.json({ error: { code: "markets_unavailable", message: "The market data service could not be reached. Start pnpm api and retry." } }, { status: 503 });
  }
}
