import { Pip } from "@/components/brand/pip";
import { PageHeader } from "@/components/shell/page-header";

export default function ReportsLoading(): React.JSX.Element {
  return (
    <div className="space-y-4">
      <PageHeader title="Reports" subtitle="Inspect performance, trading costs and risk for each simulation." />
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
        <div className="h-96 rounded-card border border-line bg-surface" />
      </div>
    </div>
  );
}
