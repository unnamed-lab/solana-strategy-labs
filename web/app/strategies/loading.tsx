import { PageHeader } from "@/components/shell/page-header";

export default function StrategiesLoading(): React.JSX.Element {
  return (
    <div className="space-y-4">
      <PageHeader title="Strategies" subtitle="Edit saved rules or build a new strategy from a starter." />
      <div role="status" className="text-sm text-muted">
        Reading saved strategies and run history…
      </div>
      <div aria-hidden="true" className="space-y-4">
        <div className="h-40 rounded-card border border-line bg-surface" />
        <div className="h-96 rounded-card border border-line bg-surface" />
      </div>
    </div>
  );
}
