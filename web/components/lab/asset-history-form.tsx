"use client";

import { useState, type ReactElement } from "react";

import { Button } from "@/components/ui/primitives";
import type { AssetCandidate, AssetHistoryChoice } from "@/lib/lab/asset";
import { HISTORY_STEP, historyWindow } from "@/lib/lab/history";
import { utc } from "@/lib/lab/readiness";

import type { AssetTimeframe } from "./asset-market-selector";

export function AssetHistoryForm({ candidate, interval, openedAt, loading, locked, capital, onLoad, onEdit, nestedInForm = false }: {
  candidate: AssetCandidate;
  interval: AssetTimeframe;
  openedAt: number;
  loading: boolean;
  locked: boolean;
  capital: number;
  onLoad: (choice: AssetHistoryChoice) => void;
  onEdit: () => void;
  /** Inside another form (strategy builder) a submit button would target the
   * outer form and this submit handler would never fire; use a plain button. */
  nestedInForm?: boolean;
}): ReactElement {
  const [timeframe, setTimeframe] = useState<AssetTimeframe>(interval);
  const [months, setMonths] = useState(interval === "1d" ? 6 : 1);
  const [amount, setAmount] = useState(String(capital));
  const [until, setUntil] = useState("");
  const cutoff = until ? Date.parse(`${until}Z`) / 1000 : null;
  const window = historyWindow(timeframe, months, cutoff === null ? openedAt : cutoff + 15);
  const aligned = window.end + 15 <= openedAt && window.start >= 0 && (cutoff === null || cutoff === window.end);
  const submit = (): void => {
    if (aligned && !loading) {
      onLoad({
        coinId: candidate.coinId, symbol: candidate.symbol, name: candidate.name,
        timeframe, start: window.start, end: window.end, capital: Number(amount),
      });
    }
  };
  return <form className="workflow-panel space-y-3" aria-label="Load asset history" aria-busy={loading} onChange={onEdit} onSubmit={(event) => {
    event.preventDefault();
    submit();
  }}>
    <h2 className="text-xl font-semibold">Load asset history</h2>
    <p className="max-w-prose text-sm leading-6 text-muted">
      {candidate.name} ({candidate.symbol.toUpperCase()}) · CoinGecko id {candidate.coinId} · USD reference price.
      CoinGecko supplies missing native {timeframe} candles where available; existing history is reused.
    </p>
    <p className="max-w-prose text-sm leading-6 text-muted">
      Coin OHLC has no candle volume. Runs price fills with fixed reference-price slippage and the
      configured fee only, with no participation cap.
    </p>
    <fieldset className="grid min-w-0 gap-3 text-sm text-muted sm:grid-cols-2" disabled={loading}>
      <legend className="sr-only">Historical simulation settings</legend>
      <label className="min-w-0 space-y-1">Candle interval<select autoComplete="off" disabled={locked} className="workflow-field" value={timeframe} onChange={(event) => {
        if (event.target.value === "1h" || event.target.value === "1d") setTimeframe(event.target.value);
      }}>{(["1h", "1d"] as const).map((tf) => <option key={tf} value={tf}>{tf}</option>)}</select></label>
      <label className="min-w-0 space-y-1">History period<select autoComplete="off" className="workflow-field" value={months} onChange={(event) => setMonths(Number(event.target.value))}>
        {[1, 2, 3, 6, 12].map((value) => <option key={value} value={value}>{value} {value === 1 ? "month" : "months"}</option>)}
      </select></label>
      <label className="min-w-0 space-y-1">End (UTC, exclusive)<input type="datetime-local" autoComplete="off" className="workflow-field" step={HISTORY_STEP[timeframe]} value={until || new Date(window.end * 1000).toISOString().slice(0, 16)} onChange={(event) => setUntil(event.target.value)} /></label>
      <label className="min-w-0 space-y-1">Starting equity (USD)<input type="number" autoComplete="off" className="workflow-field" required min="0.01" max="10000000" step="0.01" disabled={locked} value={amount} onChange={(event) => setAmount(event.target.value)} /></label>
    </fieldset>
    {aligned ? <p className="tnum text-sm text-muted">{utc(window.start)} to {utc(window.end)} (exclusive)</p> : <p role="status" className="text-sm text-warn">Align the end to a closed {timeframe} candle in UTC.</p>}
    <p className="text-xs leading-5 text-muted">
      {timeframe === "1h" ? "Hourly history loads in chunks of at most 31 days." : "Daily history loads in chunks of at most 180 days."}
      {" "}The requested dates are never shortened automatically.
    </p>
    <Button type={nestedInForm ? "button" : "submit"} variant="primary" disabled={!aligned || loading} onClick={nestedInForm ? submit : undefined}>{loading ? "Loading candles…" : "Load and validate history"}</Button>
    {loading ? <p role="status" className="text-sm text-muted">Checking the cache, fetching missing intervals and verifying the selection…</p> : null}
  </form>;
}

