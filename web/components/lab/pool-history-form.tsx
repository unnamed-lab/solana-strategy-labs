"use client";

import { useState, type ReactElement } from "react";

import { Button } from "@/components/ui/primitives";
import { HISTORY_STEP, historyWindow } from "@/lib/lab/history";
import { isResearchTimeframe, mint, RESEARCH_TIMEFRAMES, tokenBinding, utc, type ResearchTimeframe } from "@/lib/lab/readiness";

export interface HistoryChoice {
  poolId: string; timeframe: ResearchTimeframe; start: number; end: number; capital: number;
  baseMint?: string; quoteMint?: string;
}

export function PoolHistoryForm({ poolId, interval, openedAt, loading, onLoad, locked, capital, onEdit, baseMint, quoteMint }: {
  poolId: string; interval: ResearchTimeframe; openedAt: number; loading: boolean; locked: boolean;
  capital: number; onLoad: (choice: HistoryChoice) => void; onEdit: () => void;
  baseMint?: string | null; quoteMint?: string | null;
}): ReactElement {
  const [address, setAddress] = useState(poolId);
  const [timeframe, setTimeframe] = useState<ResearchTimeframe>(interval);
  const [months, setMonths] = useState(6);
  const [amount, setAmount] = useState(String(capital));
  const [until, setUntil] = useState("");
  const bare = address.trim().replace(/^solana[_:]/, "");
  const valid = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(bare);
  const cutoff = until ? Date.parse(`${until}Z`) / 1000 : null;
  const window = historyWindow(timeframe, months, cutoff === null ? openedAt : cutoff + 15);
  const aligned = window.end + 15 <= openedAt && window.start >= 0 && (cutoff === null || cutoff === window.end);
  const binding = tokenBinding(address, poolId, baseMint, quoteMint);
  const selectedMints = Boolean(mint(baseMint) && mint(quoteMint));
  return <form className="workflow-panel space-y-3" aria-label="Load pool history" aria-busy={loading} onChange={onEdit} onSubmit={event => {
    event.preventDefault();
    if (valid && aligned && !loading) onLoad({ poolId: bare, timeframe, ...window, capital: Number(amount), ...binding });
  }}>
    <h2 className="text-xl font-semibold">Load pool history</h2>
    <p className="max-w-prose text-sm leading-6 text-muted">Select a market below or paste its Solana pool address. CoinGecko supplies missing candles where available. Existing history is reused.</p>
    <p className="text-sm text-muted">{locked ? "The saved strategy sets the interval and starting equity." : "Review the starter rules or change them in Strategy before running."}</p>
    <fieldset className="grid min-w-0 gap-3 text-sm text-muted sm:grid-cols-2" disabled={loading}>
      <legend className="sr-only">Historical simulation settings</legend>
      <label className="min-w-0 space-y-1 sm:col-span-2">Solana pool address
        <input required type="text" autoComplete="off" spellCheck={false} className="workflow-field" value={address} placeholder="Paste a pool address, not a token mint" onChange={event => setAddress(event.target.value)} />
      </label>
      {address && !valid ? <p role="status" className="text-warn sm:col-span-2">Enter a complete Solana pool address (32 to 44 base58 characters).</p> : null}
      {binding.baseMint && binding.quoteMint ? <p className="text-xs leading-5 text-muted sm:col-span-2">Bound to this pool’s two mints, so a provider answer naming different tokens is refused. <span className="break-all font-mono">{binding.baseMint}</span> / <span className="break-all font-mono">{binding.quoteMint}</span></p>
        : selectedMints && bare !== poolId ? <p className="text-xs leading-5 text-warn sm:col-span-2">This address is not the selected pool, so its token mints are unbound. The provider’s pool identity is checked instead, and the loaded dataset still has to match this address.</p> : null}
      <label className="min-w-0 space-y-1">Candle interval<select autoComplete="off" disabled={locked} className="workflow-field" value={timeframe} onChange={event => {
        if (isResearchTimeframe(event.target.value)) setTimeframe(event.target.value);
      }}>{RESEARCH_TIMEFRAMES.map(tf => <option key={tf}>{tf}</option>)}</select></label>
      <label className="min-w-0 space-y-1">History period<select autoComplete="off" className="workflow-field" value={months} onChange={event => setMonths(Number(event.target.value))}>
        {[1, 2, 3, 4, 6, 12].map(value => <option key={value} value={value}>{value} {value === 1 ? "month" : "months"}</option>)}
      </select></label>
      <label className="min-w-0 space-y-1">End (UTC, exclusive)<input type="datetime-local" autoComplete="off" className="workflow-field" step={HISTORY_STEP[timeframe]} value={until || new Date(window.end * 1000).toISOString().slice(0, 16)} onChange={event => setUntil(event.target.value)} /></label>
      <label className="min-w-0 space-y-1">Starting equity (USD)<input type="number" autoComplete="off" className="workflow-field" required min="0.01" max="10000000" step="0.01" disabled={locked} value={amount} onChange={event => setAmount(event.target.value)} /></label>
    </fieldset>
    {aligned ? <p className="tnum text-sm text-muted">{utc(window.start)} to {utc(window.end)} (exclusive)</p> : <p role="status" className="text-sm text-warn">Align the end to a closed {timeframe} candle in UTC.</p>}
    <Button type="submit" variant="primary" disabled={!aligned || !valid || loading}>{loading ? "Loading candles…" : "Load and validate history"}</Button>
    {loading ? <p role="status" className="text-sm text-muted">Checking the cache, fetching missing intervals and verifying the selection…</p> : null}
  </form>;
}
