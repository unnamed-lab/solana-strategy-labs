import { Pip } from "@/components/brand/pip";
import { PageHeader } from "@/components/shell/page-header";

const ROWS = ["w-2/5", "w-3/5", "w-1/3", "w-1/2", "w-2/5", "w-1/4", "w-3/5", "w-1/3"];

export default function UniverseLoading(): React.JSX.Element {
  return (
    <div className="space-y-4">
      <PageHeader title="Universe" subtitle="Compare cached Solana pool snapshots. Check historical candles separately before running." />
      <div role="status" className="flex items-center gap-3 text-sm text-muted">
        <Pip pose="rest" size={40} bob />
        Reading cached pools…
      </div>
      <div aria-hidden="true" className="animate-pulse space-y-3 motion-reduce:animate-none">
        {ROWS.map((width) => (
          <div key={width} className="flex items-center gap-3 rounded-card border border-line bg-surface px-4 py-3">
            <div className={`h-4 ${width} rounded bg-surface-3`} />
            <div className="h-4 w-16 rounded bg-surface-3" />
            <div className="ml-auto h-4 w-20 rounded bg-surface-3" />
          </div>
        ))}
      </div>
    </div>
  );
}
