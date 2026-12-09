import { ArrowRight01Icon, ChevronDownIcon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import type { ReactNode } from "react";

import { SolanaMark } from "@/components/ui/token-icon";

export function StrategyDisclosure({ open, children }: { open: boolean; children: ReactNode }): React.JSX.Element {
  return <details open={open} className="group rounded-card border border-line bg-surface">
    <summary className="flex min-h-16 cursor-pointer list-none items-center gap-3 rounded-card px-3 py-3 sm:px-4 [&::-webkit-details-marker]:hidden">
      <HugeiconsIcon icon={ChevronDownIcon} size={16} className="shrink-0 text-muted group-open:rotate-180" aria-hidden />
      <span className="hidden sm:inline-flex"><SolanaMark size={24} /></span>
      <span className="min-w-0 flex-1"><span className="block text-sm font-semibold text-ink">Solana pool strategy lab</span><span className="mt-1 hidden text-xs text-muted sm:block">Backtest rule-based setups on Solana DEX pools, including inactive pools.</span></span>
      <span className="hidden min-h-11 items-center gap-2 rounded-input bg-accent px-4 text-xs font-semibold text-accent-ink sm:inline-flex"><span className="group-open:hidden">Open workspace</span><span className="hidden group-open:inline">Close workspace</span><HugeiconsIcon icon={ArrowRight01Icon} size={16} aria-hidden /></span>
    </summary>
    <div className="border-t border-line px-3 py-4 sm:px-4">{children}</div>
  </details>;
}
