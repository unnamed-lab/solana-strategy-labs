import type { ReactNode } from "react";
import Link from "next/link";
import { ArrowRight01Icon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";

export function ActionLink({ href, children, primary = false }: { href: string; children: ReactNode; primary?: boolean }): React.JSX.Element {
  return <Link href={href} prefetch={false} className={`m-button ${primary ? "m-primary" : "m-secondary"}`}>{children}<HugeiconsIcon icon={ArrowRight01Icon} size={18} aria-hidden /></Link>;
}

export function TextLink({ href, children }: { href: string; children: ReactNode }): React.JSX.Element {
  return <Link href={href} prefetch={false} className="m-text-link">{children}<HugeiconsIcon icon={ArrowRight01Icon} size={18} aria-hidden /></Link>;
}

export function SectionHeading({ title, children }: { title: string; children?: ReactNode }): React.JSX.Element {
  return <div className="m-section-heading"><h2>{title}</h2>{children ? <p>{children}</p> : null}</div>;
}

export function CTASection(): React.JSX.Element {
  return <section className="m-close"><div className="m-wrap m-close-layout"><div><h2>Test a strategy against its history.</h2><p>Open the workspace, set your rules and review the recorded result.<br className="m-desktop-break" /> Simulations do not place live orders.</p><span className="m-small">Guest research access. Simulation only.</span></div><div className="m-close-actions"><ActionLink href="/lab" primary>Open Strategy Lab</ActionLink><TextLink href="/historical-replay">Explore Historical Replay</TextLink></div></div></section>;
}
