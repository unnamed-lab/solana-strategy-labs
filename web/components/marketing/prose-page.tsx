import type { ReactNode } from "react";

import { MarketingPageHeader } from "./page-header";
import { CTASection } from "./primitives";

export interface ProseSection {
  id: string;
  title: string;
  body: ReactNode;
}

export function ProsePage({ title, intro, sections, cta = true }: {
  title: string;
  intro: string;
  sections: readonly ProseSection[];
  cta?: boolean;
}): React.JSX.Element {
  return <>
    <MarketingPageHeader title={title}>{intro}</MarketingPageHeader>
    <div className="m-wrap m-prose-layout">
      <nav className="m-page-index" aria-label="On this page"><p>On this page</p>{sections.map((section) => <a key={section.id} href={`#${section.id}`}>{section.title}</a>)}</nav>
      <div className="m-prose">{sections.map((section) => <section id={section.id} key={section.id}><h2>{section.title}</h2>{section.body}</section>)}</div>
    </div>
    {cta ? <CTASection /> : null}
  </>;
}
