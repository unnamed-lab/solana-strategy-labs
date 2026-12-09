"use client";

import Link from "next/link";
import { useEffect, useId, useState } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { ArrowLeft01Icon, ChevronDownIcon, MenuCollapseIcon } from "@hugeicons/core-free-icons";
import { z } from "zod";

import type { ReplayDescriptor } from "@/lib/contract/replay";
import { replayText } from "@/lib/replay/text";

const RunChoicesSchema = z.object({ runs: z.array(z.object({ id: z.string().min(1), strategy_name: z.string().optional(), label: z.string().nullable().optional() })) });
type RunChoice = z.infer<typeof RunChoicesSchema>["runs"][number];
const CONTROL = "inline-flex min-h-11 items-center justify-center gap-2 rounded-input border border-line-strong bg-surface px-3 text-xs text-ink hover:bg-surface-2 focus-visible:ring-2 focus-visible:ring-accent";

export function ReplayHeader({ descriptor, status, contextVisible, onToggleContext }: {
  descriptor: ReplayDescriptor; status: string; contextVisible: boolean; onToggleContext: () => void;
}): React.JSX.Element {
  const id = useId();
  const [open, setOpen] = useState(false);
  const [choices, setChoices] = useState<readonly RunChoice[] | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    if (!open || choices !== null) return;
    const abort = new AbortController();
    async function readChoices(): Promise<void> {
      try {
        const response = await fetch("/api/runs", { signal: abort.signal, cache: "no-store" });
        if (!response.ok) throw new Error("Run list unavailable");
        const data = RunChoicesSchema.parse(await response.json());
        if (!abort.signal.aborted) setChoices(data.runs);
      } catch {
        if (!abort.signal.aborted) setError(true);
      }
    }
    void readChoices();
    return () => abort.abort();
  }, [open, choices]);

  return <header className="replay-header flex flex-wrap items-center justify-between gap-x-4 gap-y-3">
    <div className="min-w-0">
      <nav aria-label="Replay breadcrumb" className="mb-1 flex items-center gap-2 text-xs text-muted"><Link href="/runs" className="hover:text-ink">Runs</Link><span aria-hidden>›</span><span title={descriptor.run_id}>{replayText(descriptor.run_id, 26)}</span></nav>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2"><h1 className="text-[30px] font-semibold leading-9 tracking-[-0.025em] text-ink">Historical Replay</h1><span className="inline-flex h-8 items-center gap-1.5 rounded-full border border-accent-line bg-accent-soft px-3 text-xs font-medium text-accent"><span aria-hidden className="h-1.5 w-1.5 rounded-full bg-accent" />Simulation only</span></div>
      <p className="mt-0.5 text-sm leading-5 text-muted">Replay every candle. Understand every decision.</p>
    </div>
    <div className="flex max-w-full flex-wrap items-center gap-3">
      <details className="group relative min-w-0" onToggle={(event) => setOpen(event.currentTarget.open)} onKeyDown={(event) => { if (event.key === "Escape") { event.currentTarget.open = false; event.currentTarget.querySelector("summary")?.focus(); } }}>
        <summary aria-controls={id} className={`${CONTROL} max-w-[300px] cursor-pointer list-none`}><span className="truncate" title={`${descriptor.run_id} · ${descriptor.strategy.name}`}>{replayText(descriptor.run_id, 18)} · {replayText(descriptor.strategy.name, 26)}</span><HugeiconsIcon icon={ChevronDownIcon} size={15} aria-hidden /></summary>
        <div id={id} className="absolute right-0 top-full z-40 mt-2 w-72 max-w-[85vw] overflow-hidden rounded-panel border border-line-strong bg-surface-2 p-2 shadow-lg">
          <p className="px-2 py-2 text-xs text-muted">{descriptor.data_origin === "synthetic" ? "Synthetic engine fixture" : "Recorded historical run"} · <span role="status">{status}</span></p>
          <div className="scroll-slim max-h-72 overflow-y-auto">{choices === null ? <p className="p-2 text-xs text-muted">{error ? "Run list unavailable. Browse Runs to choose another." : "Loading runs…"}</p> : choices.map((run) => <Link key={run.id} href={`/runs/${encodeURIComponent(run.id)}/replay`} aria-current={run.id === descriptor.run_id ? "page" : undefined} className="flex min-h-11 items-center rounded-input px-2 py-2 text-xs text-ink hover:bg-surface-3 aria-[current=page]:text-accent">{replayText(run.label ?? run.strategy_name ?? run.id, 80)}</Link>)}</div>
          <Link href="/runs" className="flex min-h-11 items-center border-t border-line px-2 text-xs text-accent">Browse all runs</Link>
        </div>
      </details>
      <button type="button" aria-label={contextVisible ? "Hide context" : "Show context"} title={contextVisible ? "Hide contextual panels" : "Show contextual panels"} aria-expanded={contextVisible} aria-controls="replay-context" onClick={onToggleContext} className={`${CONTROL} w-11 px-0`}><HugeiconsIcon icon={MenuCollapseIcon} size={17} aria-hidden /></button>
      <Link href="/runs" className={CONTROL}><HugeiconsIcon icon={ArrowLeft01Icon} size={15} aria-hidden />Back to Runs</Link>
    </div>
  </header>;
}
