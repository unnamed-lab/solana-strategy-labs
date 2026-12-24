import { Pip } from "@/components/brand/pip";
import { PageHeader } from "@/components/shell/page-header";

export default function ModelLabLoading(): React.JSX.Element {
  return (
    <div className="space-y-4">
      <PageHeader
        title="Model Lab"
        subtitle="Simulation only. Models earn promotion on held-out evidence, with a recorded reason. Nothing promotes itself."
      />
      <div role="status" className="flex items-center gap-3 text-sm text-muted">
        <Pip pose="rest" size={40} bob />
        Loading Model Lab.
      </div>
      <div aria-hidden="true" className="animate-pulse space-y-4 motion-reduce:animate-none">
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="h-40 rounded-card border border-line bg-surface" />
          <div className="h-40 rounded-card border border-line bg-surface" />
        </div>
        <div className="h-48 rounded-card border border-line bg-surface" />
      </div>
    </div>
  );
}
