import { ProsePage } from "@/components/marketing/prose-page";
import { ResearchAccess } from "@/components/marketing/research-access";
import { ActionLink, TextLink } from "@/components/marketing/primitives";
import { marketingMetadata } from "@/lib/marketing/metadata";

export const metadata = marketingMetadata("Access the Strategy Labs research build", "Start the current guest research workflow, understand cached-history requirements and see which capabilities do not yet have a website interface.", "/access");

export default function AccessPage(): React.JSX.Element {
  return <ProsePage title="Start with research access." intro="Strategy Lab is a simulation workspace. On hosted deployments you sign in with a Solana wallet before saving strategies or running backtests; judges may use the access code instead. The data available depends on the deployment’s cached history." sections={[
    { id: "guest", title: "Guest research access", body: <><p>Where the deployment allows it, guests can explore cached markets and inspect the EMA 20/50 starter with Open cached experiment in the Lab. When sign-in is required, the Lab shows the sign-in panel first and the server refuses saves and runs until you authenticate.</p><ActionLink href="/lab" primary>Open Strategy Lab</ActionLink></> },
    { id: "account", title: "Account and judge access", body: <ResearchAccess /> },
    { id: "history", title: "History is deployment-dependent", body: <><p>Public research reads cached data. The pool, timeframe and date range must be available and pass validation before a backtest can run. Search and validation do not import new history or spend provider quota.</p><p>Authenticated free accounts have a daily backtest allowance shown on the sign-in panel; allowances are enforced by the server and reset at midnight UTC. There is no payment flow.</p></> },
    { id: "not-available", title: "What is not available today", body: <><ul><li>There is no live market feed, venue connection, order placement or live-account protection.</li><li>The engine contains synthetic margin support, but the current website’s visual runner submits spot research.</li><li>Public 24/7 paper sessions are unavailable; forward paper is a foreground-bound beta for signed-in wallets.</li><li>Live execution, multiple-account coordination and automated stop management are planned only.</li></ul><p>These statements describe source-reviewed capability, not deployment uptime or a service-level promise.</p><TextLink href="/roadmap">Read the Strategy Labs roadmap</TextLink></> },
    { id: "requirements", title: "What to expect on the first visit", body: <><p>Start in the Lab, open a saved setup or create a draft, select a market, then validate its available candles. If history is incomplete, choose a different date range or pool.</p><p>The Run history, Strategies, Market universe, Reports and Settings pages are available from the application workspace.</p></> },
  ]} cta={false} />;
}
