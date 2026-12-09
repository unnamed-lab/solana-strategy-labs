"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ReplayDescriptorSchema } from "@/lib/contract/replay";

export function ReplayLink({ runId }: { runId: string }): React.JSX.Element {
  return <ReplayLinkForRun key={runId} runId={runId} />;
}

function ReplayLinkForRun({ runId }: { runId: string }): React.JSX.Element {
  const [availability, setAvailability] = useState<"checking" | "ready" | "unavailable">("checking");
  useEffect(() => {
    const abort = new AbortController();
    async function check(): Promise<void> {
      try {
        const response = await fetch(`/api/runs/${encodeURIComponent(runId)}/replay/v1`, { signal: abort.signal, cache: "no-store" });
        const parsed = response.ok ? ReplayDescriptorSchema.safeParse(await response.json()) : null;
        if (!abort.signal.aborted) setAvailability(parsed?.success && parsed.data.status === "ready" ? "ready" : "unavailable");
      } catch {
        if (!abort.signal.aborted) setAvailability("unavailable");
      }
    }
    void check();
    return () => abort.abort();
  }, [runId]);

  return <div><Link href={`/runs/${encodeURIComponent(runId)}/replay`} className="inline-flex min-h-11 items-center justify-center rounded-input border border-line-strong bg-surface-2 px-4 text-xs font-medium text-accent hover:bg-surface-3 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">{availability === "ready" ? "Replay backtest" : availability === "checking" ? "Check historical replay" : "Replay availability"}</Link>{availability === "unavailable" ? <p className="mt-1 text-xs leading-5 text-muted">A recorded trace or access to this run is missing. Open for details.</p> : null}</div>;
}
