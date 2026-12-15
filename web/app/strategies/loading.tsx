import { Pip } from "@/components/brand/pip";
import { PageHeader } from "@/components/shell/page-header";

export default function StrategiesLoading(): React.JSX.Element {
  return (
    <div className="space-y-4">
      <PageHeader title="Strategies" subtitle="Edit saved rules or build a new strategy from a starter." />
      <div role="status" className="flex items-center gap-3 text-sm text-muted">
        <Pip pose="rest" size={40} bob />
        Reading saved strategies and run history…
      </div>
      <div aria-hidden="true" className="space-y-4">
        <div className="h-40 rounded-card border border-line bg-surface" />
        <div className="h-96 rounded-card border border-line bg-surface" />
      </div>
    </div>
  );
}
