"use client";

import { useEffect, useState } from "react";
import type { z } from "zod";
import { ApiErrorSchema } from "@/lib/contract";

type Resource<T> = { kind: "loading" } | { kind: "ready"; data: T } | { kind: "error"; message: string };

/** Keyed responses cannot paint an old pool, strategy or range after selection changes. */
export function useResearchResource<T>(url: string | null, schema: z.ZodType<T>): {
  resource: Resource<T>; retry: () => void;
} {
  const [attempt, setAttempt] = useState(0);
  const [answer, setAnswer] = useState<{ key: string; value: Resource<T> } | null>(null);
  const key = `${url}:${attempt}`;
  useEffect(() => {
    if (url === null) return;
    const controller = new AbortController();
    void fetch(url, { signal: controller.signal, cache: "no-store" }).then(async (response) => {
      const body: unknown = await response.json().catch(() => null);
      if (!response.ok) {
        const parsed = ApiErrorSchema.safeParse(body);
        if (response.status === 401 || response.status === 403) throw new Error("This session cannot access the requested data. Reopen the original workspace and retry.");
        if (parsed.success && parsed.data.error.code === "backend_unreachable") throw new Error("The market data service is offline. Retry when the connection returns. No sample has been substituted.");
        throw new Error(parsed.success ? parsed.data.error.message : "The data service could not complete this request. Retry.");
      }
      const parsed = schema.safeParse(body);
      if (!parsed.success) throw new Error("The response did not match its data contract. Nothing has been substituted. Retry after checking the data service.");
      if (!controller.signal.aborted) setAnswer({ key, value: { kind: "ready", data: parsed.data } });
    }).catch((error: unknown) => {
      if (!controller.signal.aborted) setAnswer({ key, value: { kind: "error", message: error instanceof Error && !(error instanceof TypeError) ? error.message : "The data service is offline. Check your connection and retry." } });
    });
    return () => controller.abort();
  }, [url, schema, key]);
  return { resource: answer?.key === key ? answer.value : { kind: "loading" }, retry: () => setAttempt((value) => value + 1) };
}
