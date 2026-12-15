import { MarketingPageHeader } from "@/components/marketing/page-header";
import { CTASection, TextLink } from "@/components/marketing/primitives";
import { ReplayDemo } from "@/components/marketing/replay-demo";
import { getMarketingDemo } from "@/lib/marketing/demo-server";
import { marketingMetadata } from "@/lib/marketing/metadata";

export const metadata = marketingMetadata("Historical trade replay", "Play and step through recorded strategy decisions. Inspect reached candles, trade fills, protection levels and account equity without live execution.", "/historical-replay");

export default async function HistoricalReplayPage(): Promise<React.JSX.Element> {
  return <>
    <MarketingPageHeader title="See what happened inside the backtest.">Replay a supported completed run, candle by candle. Inspect the recorded decisions and account state that produced its result.</MarketingPageHeader>
    <div className="m-wrap"><ReplayDemo demo={await getMarketingDemo()} /></div>
    <section className="m-section"><div className="m-wrap m-overview-grid"><article className="m-overview-item"><h2 style={{ fontSize: "var(--m-card-heading)" }}>A signal is not a fill.</h2><p>A rule becomes true at a completed close. A pending action and a recorded execution are separate events. Replay lets you inspect that sequence instead of treating an indicator cross as a trade.</p></article><article className="m-overview-item"><h2 style={{ fontSize: "var(--m-card-heading)" }}>The account follows the candle.</h2><p>Equity, realised and unrealised PnL, costs and reached position details refer to the replay cursor. Rewind to inspect earlier state; final results do not become earlier knowledge.</p></article><article className="m-overview-item"><h2 style={{ fontSize: "var(--m-card-heading)" }}>Evidence has a boundary.</h2><p>Entries, exits and protection levels come from the recorded trace. Unrecorded fields are not guessed. Not every legacy run has a compatible trace, and private research requires its owning session.</p></article><article className="m-overview-item"><h2 style={{ fontSize: "var(--m-card-heading)" }}>Playback is not execution.</h2><p>Speed, chart view and timeline position change the presentation only. Replay neither edits the completed strategy nor places an order. The public demonstration uses synthetic engine data.</p></article></div></section>
    <section className="m-section m-section-alt"><div className="m-wrap m-split"><h2>Open the result<br />before the replay.</h2><div className="m-split-copy"><p>Create a valid backtest in Lab, then open its result from Runs. If an admitted trace exists, historical replay becomes available. If it does not, the stored result remains readable.</p><p>Large recordings can exceed browser safety limits. A replay refusal is not evidence that a result has been verified or invalidated.</p><TextLink href="/runs">Open recorded runs</TextLink></div></div></section>
    <CTASection />
  </>;
}
