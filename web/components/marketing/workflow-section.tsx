import { WORKFLOW } from "@/lib/marketing/content";

import { SectionHeading, TextLink } from "./primitives";

export function WorkflowSection(): React.JSX.Element {
  return <section className="m-section m-section-alt" id="workflow">
    <div className="m-wrap">
      <SectionHeading title="Research from rule to risk.">
        Four stages are available today. Public paper sessions and live execution are planned, not supported in the current workflow.
      </SectionHeading>
      <div className="m-workflow-track" aria-hidden><span className="m-workflow-progress" /></div>
      <ol className="m-workflow" aria-label="Strategy Labs research and roadmap steps">
        {WORKFLOW.map((step) => <li key={step.title} data-status={step.status}>
          <h3>{step.title}</h3>
          <p>{step.text}</p>
          <span className="m-workflow-status">{step.status}</span>
        </li>)}
      </ol>
      <div style={{ marginTop: "var(--m-space-lg)" }}><TextLink href="/how-it-works">Read the research workflow</TextLink></div>
    </div>
  </section>;
}
