"use client";

import { Component, type ErrorInfo, type ReactNode } from "react";
import dynamic from "next/dynamic";

import { formatPercent, formatPrice, formatSignedUsd, formatUsd } from "@/lib/format";
import { demoEventTitle, demoFrameAt, reachedDemoEvents, type DemoTrace } from "@/lib/marketing/demo";

import { TextLink } from "./primitives";

const DemoChart = dynamic(() => import("./demo-chart").then((module) => module.DemoChart), {
  ssr: false,
  loading: () => <div className="m-chart-skeleton" role="status"><span /><span /><p>Preparing the synthetic chart…</p><span /></div>,
});

class ChartBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  override state = { failed: false };
  static getDerivedStateFromError(): { failed: boolean } { return { failed: true }; }
  override componentDidCatch(_error: Error, _info: ErrorInfo): void {
    // The fallback keeps the same recorded values and data table available.
  }
  override render(): ReactNode {
    if (this.state.failed) return <div className="m-error-box"><p>The interactive chart could not load. The recorded values and candle table remain available.</p><button type="button" className="m-button m-secondary" onClick={() => this.setState({ failed: false })}>Retry chart</button></div>;
    return this.props.children;
  }
}

export function PreviewMetrics({ trace, cursor, animate = false }: { trace: DemoTrace; cursor: number; animate?: boolean }): React.JSX.Element {
  const frame = demoFrameAt(trace, cursor);
  if (frame === null) return <p className="m-chart-fallback">No recorded frame is available.</p>;
  const account = frame.account;
  const countUp = (value: number, format: "usd" | "percent" | "drawdown", finalValue: string): {
    "data-count-up"?: string;
    "data-count-value"?: number;
    "data-count-format"?: string;
    "data-count-final"?: string;
  } => animate ? { "data-count-up": "", "data-count-value": value, "data-count-format": format, "data-count-final": finalValue } : {};
  return <dl className="m-preview-metrics">
    <div className="m-preview-metric"><dt>Recorded equity</dt><dd {...countUp(account.equity_usd, "usd", formatUsd(account.equity_usd))}>{formatUsd(account.equity_usd)}</dd></div>
    <div className="m-preview-metric"><dt>Return at this candle</dt><dd className={account.return_fraction < 0 ? "m-negative" : "m-positive"} {...countUp(account.return_fraction, "percent", formatPercent(account.return_fraction))}>{formatPercent(account.return_fraction)}</dd></div>
    <div className="m-preview-metric"><dt>Max drawdown so far</dt><dd className="m-negative" {...countUp(-account.max_drawdown_fraction, "drawdown", formatPercent(-account.max_drawdown_fraction))}>{formatPercent(-account.max_drawdown_fraction)}</dd></div>
    <div className="m-preview-metric"><dt>Recorded fees</dt><dd {...countUp(account.fees_usd, "usd", formatUsd(account.fees_usd))}>{formatUsd(account.fees_usd)}</dd></div>
  </dl>;
}

export function ProductPreview({ trace, cursor = 158, interactive = false }: { trace: DemoTrace; cursor?: number; interactive?: boolean }): React.JSX.Element {
  const frame = demoFrameAt(trace, cursor);
  const events = reachedDemoEvents(trace, cursor);
  const last = [...events].reverse().find((event) => event.kind === "entry" || event.kind === "exit") ?? events.at(-1);
  const position = frame?.position;
  const outcomeDescription = last?.detail === "stopLoss"
    ? "The initial stop was below entry. This recorded trade closes at a loss after modelled costs."
    : last?.detail === "trailingStop"
      ? "The trailing stop rose above entry before price turned. This synthetic margin trace closes with a recorded gain after modelled costs."
      : last?.detail === "takeProfit"
        ? "The candle reached its target. This recorded trade closes with a gain after modelled costs."
        : last?.kind === "entry"
          ? "The preceding close generated a signal. The engine recorded a fill at the next open, including modelled slippage."
          : "Step through the recording to inspect the next decision.";
  return <div className="m-product-frame" data-testid="product-preview">
    <div className="m-preview-top"><div className="m-preview-title">Strategy Lab <span>/ {interactive ? "Replay demonstration" : "Recorded research"}</span></div><span className="m-preview-scope">Illustrative · synthetic {trace.mode === "synthetic margin" ? "margin" : "spot"} · 15m</span></div>
    <div className="m-preview-body">
      <div className="m-preview-chart"><ChartBoundary><DemoChart trace={trace} cursor={cursor} tall={interactive} /></ChartBoundary></div>
      <aside className="m-preview-rail" aria-label="Recorded decision evidence">
        <p className="m-evidence-label">Decision evidence</p>
        <div className="m-evidence-event" data-tone={last?.pnl != null ? last.pnl < 0 ? "negative" : "positive" : "neutral"}>{demoEventTitle(last)}</div>
        <p>{outcomeDescription}</p>
        <dl className="m-evidence-dl">
          <div><dt>Account model</dt><dd>{trace.mode === "spot" ? "Spot" : `Synthetic margin · ${trace.maxLeverage}× cap`}</dd></div>
          <div><dt>Position</dt><dd>{position ? `${position.side === "long" ? "Long" : "Short"} · open` : "Flat"}</dd></div>
          {position ? <><div><dt>Entry</dt><dd>{formatPrice(position.entry_price)}</dd></div><div><dt>Stop loss</dt><dd>{position.stop_price === null ? "Not recorded" : formatPrice(position.stop_price)}</dd></div><div><dt>Take profit</dt><dd>{position.target_price === null ? "Not recorded" : formatPrice(position.target_price)}</dd></div></> : last?.pnl != null ? <div><dt>Last trade PnL</dt><dd className={last.pnl < 0 ? "m-negative" : "m-positive"}>{formatSignedUsd(last.pnl)}</dd></div> : null}
          <div><dt>Closed trades so far</dt><dd>{frame?.account.completed_trades ?? "Unavailable"}</dd></div>
          {frame !== null && frame.account.completed_trades < 30 ? <div><dt>Sample size</dt><dd>Low · {frame.account.completed_trades} trades</dd></div> : null}
        </dl>
        <TextLink href="/historical-replay">Inside historical replay</TextLink>
      </aside>
    </div>
    <PreviewMetrics trace={trace} cursor={cursor} animate={!interactive} />
  </div>;
}
