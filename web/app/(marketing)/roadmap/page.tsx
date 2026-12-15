import { MarketingPageHeader } from "@/components/marketing/page-header";
import { CTASection, SectionHeading, TextLink } from "@/components/marketing/primitives";
import { ROADMAP_GROUPS } from "@/lib/marketing/content";
import { marketingMetadata } from "@/lib/marketing/metadata";

export const metadata = marketingMetadata(
  "Strategy Labs roadmap",
  "See the current simulation research features, work in development and planned live-trading concepts. No live orders are placed.",
  "/roadmap",
);

export default function RoadmapPage(): React.JSX.Element {
  return <>
    <MarketingPageHeader title="From historical testing to live markets." className="m-roadmap-hero" action>
      Strategy Labs is simulation-only today. This roadmap separates the current research workflow from features in development and future trading concepts.
    </MarketingPageHeader>
    <section className="m-section m-section-alt" id="roadmap-status">
      <div className="m-wrap">
        <SectionHeading title="Current capability and future plans.">
          Status reflects the reviewed code and public workflow. Planned items have no delivery dates or selected venue providers.
        </SectionHeading>
        <div className="m-roadmap-grid">
          {ROADMAP_GROUPS.map((group) => (
            <section className="m-roadmap-column" data-status={group.id} key={group.id} aria-labelledby={`roadmap-${group.id}`}>
              <h2 id={`roadmap-${group.id}`}>{group.status}</h2>
              <p className="m-roadmap-summary">{group.summary}</p>
              <ul>
                {group.items.map((item) => (
                  <li key={item.id}>
                    <article className="m-roadmap-item">
                      <h3>{item.title}</h3>
                      <p>{item.description}</p>
                      {"href" in item && "linkLabel" in item ? <TextLink href={item.href}>{item.linkLabel}</TextLink> : null}
                    </article>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      </div>
    </section>
    <section className="m-section" id="multi-account-roadmap">
      <div className="m-wrap m-risk-layout">
        <div className="m-split-copy">
          <h2>One workspace. Multiple trading accounts.</h2>
          <p>This is a planned direction, not a current account connection. No wallets or trading accounts are connected by the public website.</p>
          <p>Future account support would need clear separation between account equity, exposure, independent risk limits and execution status.</p>
          <TextLink href="/access">Check current access and capability status</TextLink>
        </div>
        <dl className="m-risk-list" aria-label="Planned multi-account capabilities">
          <div><dt>Monitor separately</dt><dd>Review equity and exposure by supported account.</dd></div>
          <div><dt>Set account limits</dt><dd>Configure risk limits for each eligible account.</dd></div>
          <div><dt>Review execution</dt><dd>Inspect execution status and failures independently.</dd></div>
          <div><dt>Coordinate cautiously</dt><dd>Strategy coordination would remain subject to portfolio risk controls.</dd></div>
        </dl>
      </div>
    </section>
    <section className="m-section m-section-alt" id="planned-risk">
      <div className="m-wrap m-split">
        <div className="m-split-copy">
          <h2>Risk analysis, with its limits in view.</h2>
          <p>The current engine models strategy sizing, stops, exposure and drawdown. It does not protect capital in a live account.</p>
          <p>Automated stop management is planned. Any future implementation would need to tighten protective stops without loosening them, and must be tested before it could be described as available.</p>
          <TextLink href="/risk-disclosure">Read the current risk disclosure</TextLink>
        </div>
        <dl className="m-risk-list" aria-label="Current and planned risk controls">
          <div><dt>Available in simulation</dt><dd>Review run assumptions, modelled costs, drawdown and recorded risk events.</dd></div>
          <div><dt>Planned for later</dt><dd>Account-level and portfolio-level monitoring, with no claim of live enforcement today.</dd></div>
        </dl>
      </div>
    </section>
    <section className="m-section">
      <div className="m-wrap m-roadmap-actions">
        <SectionHeading title="Start with research that works today.">
          Open the current spot research workflow or inspect a recorded synthetic replay. Neither route places an order.
        </SectionHeading>
        <div className="m-actions">
          <TextLink href="/lab">Open Strategy Lab</TextLink>
          <TextLink href="/historical-replay">Explore Historical Replay</TextLink>
        </div>
      </div>
    </section>
    <CTASection />
  </>;
}
