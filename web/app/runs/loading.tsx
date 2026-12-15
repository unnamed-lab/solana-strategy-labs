import { Pip } from "@/components/brand/pip";
import { PageHeader } from "@/components/shell/page-header";

export default function RunsLoading(): React.JSX.Element {
  return (
    <div className="space-y-4">
      <PageHeader title="Runs" subtitle="Open a run to inspect its recorded trades and risk events." />
      <div role="status" className="flex items-center gap-3 text-sm text-muted">
        <Pip pose="rest" size={40} bob />
        Reading stored runs…
      </div>
      <div aria-hidden="true" className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="h-96 rounded-card border border-line bg-surface" />
        <div className="h-96 rounded-card border border-line bg-surface" />
      </div>
    </div>
  );
}
