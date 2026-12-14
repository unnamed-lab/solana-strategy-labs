import { FAQAccordion } from "@/components/marketing/faq-accordion";
import { MarketingPageHeader } from "@/components/marketing/page-header";
import { CTASection, TextLink } from "@/components/marketing/primitives";
import { marketingMetadata } from "@/lib/marketing/metadata";

export const metadata = marketingMetadata("Strategy Labs questions and answers", "Answers about simulation-only research, historical replay, data coverage, modelled fees, guest access and the limits of backtesting.", "/faq");

export default function FAQPage(): React.JSX.Element {
  return <><MarketingPageHeader title="Before you start researching.">Straight answers about the current build, its data and the limits of simulated results.</MarketingPageHeader><section className="m-section" style={{ paddingTop: 0 }}><div className="m-wrap m-faq-layout"><div><h2>Product questions</h2><TextLink href="/research-methodology">Read the full methodology</TextLink></div><FAQAccordion full /></div></section><CTASection /></>;
}
