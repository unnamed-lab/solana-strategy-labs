import type { ReactElement, ReactNode } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { Shield01Icon } from "@hugeicons/core-free-icons";

export function PageHeader({ title, subtitle, actions }: {
  title: string; subtitle: string; actions?: ReactNode;
}): ReactElement {
  return <header className="flex min-w-0 flex-wrap items-center justify-between gap-x-5 gap-y-3 pb-1">
    <div className="min-w-0 flex-[1_1_24rem]">
      <h1 className="text-2xl font-semibold tracking-[-0.025em] text-ink sm:text-3xl">{title}</h1>
      <p className="mt-1 max-w-prose text-sm leading-5 text-muted">{subtitle}</p>
    </div>
    <div className="flex min-w-0 flex-wrap items-center gap-3">
      {actions}
      <span className="inline-flex items-center gap-2 rounded-input border border-line bg-surface px-3 py-2 text-xs font-medium text-muted">
        <HugeiconsIcon icon={Shield01Icon} size={17} aria-hidden className="text-pos" />Simulation only
      </span>
    </div>
  </header>;
}
