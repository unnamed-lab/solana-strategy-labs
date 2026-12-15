import Link from "next/link";

import { BrandMark } from "@/components/shell/brand-mark";

const GROUPS = [
  { title: "Product", links: [["Overview", "/product"], ["Features", "/features"], ["Roadmap", "/roadmap"], ["Historical replay", "/historical-replay"], ["Access this build", "/access"]] },
  { title: "Research", links: [["How it works", "/how-it-works"], ["Methodology", "/research-methodology"], ["Learning guide", "/learn"], ["FAQ", "/faq"]] },
  { title: "Workspace", links: [["Strategy Lab workspace", "/lab"], ["Strategies", "/strategies"], ["Run history", "/runs"], ["Market universe", "/universe"]] },
] as const;

export function MarketingFooter(): React.JSX.Element {
  return (
    <footer className="m-footer">
      <div className="m-wrap">
        <div className="m-footer-top">
          <div className="m-footer-brand">
            <Link href="/" className="m-brand"><BrandMark className="m-brand-mark" /><span>Strategy Labs</span></Link>
            <p>Test strategies against history.<br />Inspect the assumptions.</p>
            <span className="m-simulation">Simulation only</span>
          </div>
          {GROUPS.map((group) => <div key={group.title} className="m-footer-group"><p>{group.title}</p><ul>{group.links.map(([label, href]) => <li key={href}><Link href={href} prefetch={false}>{label}</Link></li>)}</ul></div>)}
        </div>
        <div className="m-footer-legal">
          <span>© 2026 Strategy Labs</span>
          <Link href="/privacy">Privacy</Link><Link href="/terms">Terms</Link><Link href="/risk-disclosure">Risk disclosure</Link>
          <a href="https://github.com/unnamed-lab" rel="noreferrer">GitHub / support</a>
          <a href="https://x.com/unnamedcodes" rel="noreferrer">X</a>
        </div>
        <div className="m-footer-note"><p>Simulation is not live trading. Historical and synthetic results do not predict future performance. Not financial advice.</p><p>Market data by <a href="https://www.coingecko.com/en/api" rel="noreferrer">CoinGecko</a>. Demonstrations use labelled synthetic data. Charts by <a href="https://www.tradingview.com/" rel="noreferrer">TradingView Lightweight Charts™</a>.</p></div>
      </div>
    </footer>
  );
}
