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
      <div aria-hidden="true" className="animate-pulse space-y-4 motion-reduce:animate-none">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[0, 1, 2].map((index) => (
            <div key={index} className="space-y-3 rounded-card border border-line bg-surface p-4">
              <div className="h-4 w-1/2 rounded bg-surface-3" />
              <div className="h-4 w-3/4 rounded bg-surface-3" />
              <div className="h-4 w-1/3 rounded bg-surface-3" />
            </div>
          ))}
        </div>
        <div className="h-96 rounded-card border border-line bg-surface" />
      </div>
    </div>
  );
}
