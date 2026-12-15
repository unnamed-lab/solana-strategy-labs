import type { ReactElement } from "react";
import { WorkflowSteps } from "@/components/ui/workflow-steps";

export const EDITOR_STEPS = [
  { label: "Details" }, { label: "Market & history", short: "Market" },
  { label: "Entry rules", short: "Entry" }, { label: "Exit rules", short: "Exit" },
  { label: "Risk & costs", short: "Risk" }, { label: "Review & save", short: "Review" },
];

export function BuilderSectionNav({ stage, disabled, move }: {
  stage: number; disabled: boolean; move: (index: number) => void;
}): ReactElement {
  return <WorkflowSteps label="Strategy sections" steps={EDITOR_STEPS} current={stage} disabled={disabled} onChange={move} />;
}
