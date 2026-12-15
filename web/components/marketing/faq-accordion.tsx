import { FAQ_ITEMS } from "@/lib/marketing/content";

export function FAQAccordion({ full = false }: { full?: boolean }): React.JSX.Element {
  const items = full ? FAQ_ITEMS : FAQ_ITEMS.filter((item) => ["live", "paper", "accounts", "stops", "guarantee"].includes(item.id));
  return <div className="m-faq-list">{items.map((item) => <details key={item.id} id={`faq-${item.id}`}><summary>{item.question}</summary><p>{item.answer}</p></details>)}</div>;
}
