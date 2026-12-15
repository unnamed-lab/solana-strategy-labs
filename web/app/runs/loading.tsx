import { Pip } from "@/components/brand/pip";
import { PageHeader } from "@/components/shell/page-header";

const ROWS = ["w-2/5", "w-3/5", "w-1/3", "w-1/2", "w-2/5", "w-1/4"];

export default function RunsLoading(): React.JSX.Element {
  return (
    <div className="space-y-4">
      <PageHeader title="Runs" subtitle="Open a run to inspect its recorded trades and risk events." />
      <div role="status" className="flex items-center gap-3 text-sm text-muted">
        <Pip pose="rest" size={40} bob />
        Reading stored runs…
      </div>
      <div aria-hidden="true" className="animate-pulse space-y-4 motion-reduce:animate-none">
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {[0, 1, 2, 3].map((index) => (
            <div key={index} className="h-24 rounded-card border border-line bg-surface" />
          ))}
        </div>
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
          <div className="space-y-3 rounded-card border border-line bg-surface p-4">
            {ROWS.map((width) => (
              <div key={width} className="flex items-center gap-3">
                <div className={`h-4 ${width} rounded bg-surface-3`} />
                <div className="h-4 w-16 rounded bg-surface-3" />
                <div className="ml-auto h-4 w-20 rounded bg-surface-3" />
              </div>
            ))}
          </div>
          <div className="h-96 rounded-card border border-line bg-surface" />
        </div>
      </div>
    </div>
  );
}
