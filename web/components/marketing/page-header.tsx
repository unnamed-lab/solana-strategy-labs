import { ActionLink } from "./primitives";

export function MarketingPageHeader({ title, children, action = false, className = "" }: {
  title: string;
  children: React.ReactNode;
  action?: boolean;
  className?: string;
}): React.JSX.Element {
  return (
    <section className={`m-page-hero ${className}`}>
      <div className="m-wrap">
        <h1>{title}</h1>
        <p>{children}</p>
        {action ? <div className="m-actions"><ActionLink href="/lab" primary>Open Strategy Lab</ActionLink><ActionLink href="/historical-replay">Explore Historical Replay</ActionLink></div> : null}
        <span className="m-simulation">Simulation only</span>
      </div>
    </section>
  );
}
