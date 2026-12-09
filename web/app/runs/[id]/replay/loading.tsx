import { PageHeader } from "@/components/shell/page-header";

export default function ReplayLoading(): React.JSX.Element {
  return <div className="space-y-4"><PageHeader title="Historical replay" subtitle="Recorded simulation, not a live market feed" /><div role="status" className="text-sm text-muted">Reading the stored replay identity…</div><div aria-hidden="true" className="h-96 rounded-card border border-line bg-surface" /></div>;
}
