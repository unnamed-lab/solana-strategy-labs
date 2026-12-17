import { Pip } from "@/components/brand/pip";
import { PageHeader } from "@/components/shell/page-header";

export default function LabLoading(): React.JSX.Element {
  return (
    <div className="space-y-4">
      <PageHeader title="Strategy Lab" subtitle="Test a strategy on historical Solana pool or asset reference prices before risking capital." />
      <div role="status" className="flex items-center gap-3 text-sm text-muted">
        <Pip pose="rest" size={40} bob />
        Loading the Lab…
      </div>
      <div aria-hidden="true" className="animate-pulse space-y-4 motion-reduce:animate-none">
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_360px]">
          <div className="space-y-3 rounded-card border border-line bg-surface p-4">
            <div className="h-64 rounded bg-surface-3" />
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              {[0, 1, 2, 3].map((index) => (
                <div key={index} className="h-24 rounded-card border border-line bg-surface-2" />
              ))}
            </div>
            <div className="h-40 rounded bg-surface-3" />
          </div>
          <div className="h-96 rounded-card border border-line bg-surface" />
        </div>
      </div>
    </div>
  );
}
