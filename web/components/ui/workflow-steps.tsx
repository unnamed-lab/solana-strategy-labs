import type { ReactElement } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { CheckmarkCircle02Icon } from "@hugeicons/core-free-icons";

export function WorkflowSteps({ label, steps, current, onChange, disabled }: {
  label: string; steps: readonly { label: string; short?: string; complete?: boolean }[];
  current: number; onChange: (index: number) => void; disabled?: boolean;
}): ReactElement {
  return <nav aria-label={label} className="min-w-0 border-y border-line py-2">
    <ol className="flex min-w-0 items-center justify-between gap-1 sm:gap-3">
      {steps.map((step, index) => <li key={step.label} className={`flex min-w-0 items-center gap-3 ${index < steps.length - 1 ? "sm:flex-1" : ""}`}>
        <button type="button" disabled={disabled} aria-current={index === current ? "step" : undefined}
          aria-label={`${index + 1}. ${step.label}${step.complete ? ", complete" : ""}`}
          className={`flex min-h-11 min-w-0 flex-col items-center gap-1 rounded-input py-1 text-xs font-medium transition-colors hover:text-ink sm:flex-row sm:gap-2 sm:px-1 sm:text-sm ${index === current ? "text-accent" : "text-muted"}`}
          onClick={() => onChange(index)}>
          {step.complete && current !== index ? <HugeiconsIcon icon={CheckmarkCircle02Icon} size={24} className="shrink-0 text-pos" aria-hidden /> :
            <span className={`tnum grid size-6 shrink-0 place-items-center rounded-full border text-xs ${current === index ? "border-accent bg-accent font-semibold text-accent-ink" : "border-line-strong bg-surface"}`}>{index + 1}</span>}
          <span className="hidden xl:inline">{step.label}</span><span className="xl:hidden">{step.short ?? step.label}</span>
        </button>
        {index < steps.length - 1 ? <span aria-hidden className={`hidden h-px flex-1 sm:block ${step.complete ? "bg-accent-line" : "bg-line-strong"}`} /> : null}
      </li>)}
    </ol>
  </nav>;
}
