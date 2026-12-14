import { formatPercent, formatUsd } from "@/lib/format";
import { demoFrameAt, type DemoTrace } from "@/lib/marketing/demo";

export function RuleVisual(): React.JSX.Element {
  return <div className="m-rule-visual" aria-label="Illustrative strategy configuration"><div><span>Entry rule</span><code>Close crosses above SMA 20</code></div><div><span>Exit rule</span><code>Close crosses below SMA 40</code></div><div><span>Stop loss</span><code>3% from entry</code></div><div><span>Take profit</span><code>2 × initial risk</code></div><div><span>Account</span><code>Spot · simulation only</code></div></div>;
}

export function PeriodVisual(): React.JSX.Element {
  return <div><div className="m-periods"><div><p>Training</p><strong>60%</strong><span>Develop the idea</span></div><div><p>Validation</p><strong>20%</strong><span>Check behaviour</span></div><div><p>Out of sample</p><strong>20%</strong><span>Inspect the holdout</span></div></div><p className="m-small">Default chronological bar-count split of one continuous run. These are period shares, not returns.</p></div>;
}

export function ResultContext({ demo }: { demo: DemoTrace }): React.JSX.Element {
  const account = demoFrameAt(demo, 158)?.account;
  if (!account) return <p>No recording is available.</p>;
  return <div><div className="m-comparison-proof"><div className="m-isolated-result"><p>Return alone</p><strong>{formatPercent(account.return_fraction)}</strong><p>What happened along the way?</p></div><div className="m-context-result"><h3>The same recorded result</h3><dl><div><dt>Max drawdown</dt><dd className="tnum m-negative">{formatPercent(-account.max_drawdown_fraction)}</dd></div><div><dt>Fees paid</dt><dd className="tnum">{formatUsd(account.fees_usd)}</dd></div><div><dt>Closed trades</dt><dd className="tnum">{account.completed_trades}</dd></div><div><dt>Winning / losing</dt><dd className="tnum">{account.wins} / {account.losses}</dd></div><div><dt>Sample confidence</dt><dd>Low · 2 trades</dd></div></dl></div></div><p className="m-proof-disclosure">Illustrative synthetic fixture through candle 159. Not a historical market result or a strategy recommendation.</p></div>;
}
