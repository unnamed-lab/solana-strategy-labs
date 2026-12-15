import { MarketingPageHeader } from "@/components/marketing/page-header";
import { CTASection, TextLink } from "@/components/marketing/primitives";
import { ProductPreview } from "@/components/marketing/product-preview";
import { PRODUCT_AREAS } from "@/lib/marketing/content";
import { getMarketingDemo } from "@/lib/marketing/demo-server";
import { marketingMetadata } from "@/lib/marketing/metadata";

export const metadata = marketingMetadata("The Strategy Labs research workspace", "See how Strategy Labs connects saved strategies, validated history, backtests, recorded replay and performance reports.", "/product");

export default async function ProductPage(): Promise<React.JSX.Element> {
  const demo = await getMarketingDemo();
  return <>
    <MarketingPageHeader title="One experiment. A connected research record." action>Strategy Labs connects rules, cached market history and recorded outcomes. Start with an idea and keep the evidence behind it.</MarketingPageHeader>
    <div className="m-wrap"><ProductPreview trace={demo.traces.spot} cursor={152} /></div>
    <section className="m-section"><div className="m-wrap m-overview-grid">{PRODUCT_AREAS.map((area) => <article key={area.href} className="m-overview-item"><h2 style={{ fontSize: "var(--m-card-heading)" }}>{area.title}</h2><p>{area.description}</p><ul>{area.details.map((detail) => <li key={detail}>{detail}</li>)}</ul><TextLink href={area.href}>Open {area.title}</TextLink></article>)}</div></section>
    <section className="m-section m-section-alt"><div className="m-wrap m-split"><h2>Research first. Execution is not available.</h2><div className="m-split-copy"><p>The current Strategy Lab workspace focuses on cached historical research and recorded replay. It places no live orders and connects to no trading account.</p><p>Wallet sign-in and result anchoring are available in the workspace. Forward paper sessions are a foreground-bound beta for signed-in wallets, with no public 24/7 workflow. Live trading and account coordination are planned.</p><TextLink href="/roadmap">Read the Strategy Labs roadmap</TextLink></div></div></section>
    <CTASection />
  </>;
}
