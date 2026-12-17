import { Pip } from "@/components/brand/pip";
import { PageHeader } from "@/components/shell/page-header";

export default function SettingsLoading(): React.JSX.Element {
  return (
    <div className="space-y-4">
      <PageHeader title="Settings" subtitle="Personalise your research workspace on this browser." />
      <div role="status" className="flex items-center gap-3 text-sm text-muted">
        <Pip pose="rest" size={40} bob />
        Loading settings…
      </div>
      <div aria-hidden="true" className="animate-pulse max-w-2xl space-y-4 motion-reduce:animate-none">
        {[0, 1, 2].map((index) => (
          <div key={index} className="space-y-3 rounded-card border border-line bg-surface p-4">
            <div className="h-4 w-1/3 rounded bg-surface-3" />
            <div className="h-10 rounded bg-surface-3" />
          </div>
        ))}
      </div>
    </div>
  );
}
