"use client";

import Link from "next/link";

import { Pip } from "@/components/brand/pip";
import { PageHeader } from "@/components/shell/page-header";

export default function ReplayError({ reset }: { reset: () => void }): React.JSX.Element {
  return <div className="space-y-4"><PageHeader title="Historical replay" subtitle="Recorded simulation, not a live market feed" /><section className="rounded-card border border-line bg-surface p-6"><div className="mb-4"><Pip pose="react" size={72} bob /></div><h2 className="text-lg text-ink">Replay could not be opened</h2><p role="alert" className="mt-3 text-sm text-muted">The saved run is unchanged. Retry reading its recorded trace, or return to Runs.</p><div className="mt-4 flex gap-4"><button type="button" onClick={reset} className="min-h-11 rounded-input bg-accent px-4 text-sm font-semibold text-accent-ink">Retry</button><Link href="/runs" className="inline-flex min-h-11 items-center text-sm text-accent">Back to runs</Link></div></section></div>;
}
