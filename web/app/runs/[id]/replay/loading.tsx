import { Pip } from "@/components/brand/pip";
import { PageHeader } from "@/components/shell/page-header";

export default function ReplayLoading(): React.JSX.Element {
  return <div className="space-y-4"><PageHeader title="Historical replay" subtitle="Recorded simulation, not a live market feed" /><div role="status" className="flex items-center gap-3 text-sm text-muted"><Pip pose="rest" size={40} bob />Reading the stored replay identity…</div><div aria-hidden="true" className="h-96 rounded-card border border-line bg-surface" /></div>;
}
