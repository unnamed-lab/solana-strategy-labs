"use client";

import Link from "next/link";

import { Pip } from "@/components/brand/pip";
import { PageHeader } from "@/components/shell/page-header";

export default function RunsError({ reset }: { error: Error & { digest?: string }; reset: () => void }): React.JSX.Element {
  return (
    <div className="space-y-4">
      <PageHeader title="Runs" subtitle="Open a run to inspect its recorded trades and risk events." />
      <section className="rounded-card border border-line bg-surface p-6">
        <div className="mb-4"><Pip pose="react" size={72} bob /></div>
        <h2 className="text-lg text-ink">Runs could not be loaded</h2>
        <p role="alert" className="mt-3 text-sm text-muted">
          Stored results are unchanged. Retry the read, or set up a new backtest while the backend recovers.
        </p>
        <div className="mt-4 flex flex-wrap gap-4">
          <button
            type="button"
            onClick={reset}
            className="min-h-11 rounded-input bg-accent px-4 text-sm font-semibold text-accent-ink"
          >
            Retry
          </button>
          <Link href="/lab" className="inline-flex min-h-11 items-center text-sm text-accent">
            Open the Lab
          </Link>
        </div>
      </section>
    </div>
  );
}
