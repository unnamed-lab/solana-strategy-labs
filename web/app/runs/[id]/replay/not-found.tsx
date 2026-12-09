import Link from "next/link";

import { PageHeader } from "@/components/shell/page-header";

export default function ReplayNotFound(): React.JSX.Element {
  return <div className="space-y-4"><PageHeader title="Historical replay" subtitle="Simulation only" /><section className="rounded-card border border-line bg-surface p-6"><h2 className="text-lg text-ink">Run not found</h2><p className="mt-3 text-sm text-muted">Choose a stored completed run from the run history.</p><Link href="/runs" className="mt-3 inline-flex min-h-11 items-center text-sm text-accent">Open run history</Link></section></div>;
}
