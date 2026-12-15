"use client";

import Link from "next/link";
import { useState, type ReactElement } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { InformationCircleIcon } from "@hugeicons/core-free-icons";
import { Button } from "@/components/ui/primitives";
import { GUIDE_KEY, readPreference, usePreference } from "@/lib/prefs";

const GUIDE = [
  ["Welcome to Strategy Lab", "Choose a market, configure a strategy, validate its history and inspect the simulated result. No live orders are placed. Sign in with a wallet to save strategies and run backtests; judges can use the access code instead."],
  ["Choose a market", "Pick a Solana pool (on-chain trades) or an asset reference price such as Bitcoin or Ethereum. They are different data: a pool is a trading venue, a reference price is an aggregated market series. Each candle summarises one interval; a current price alone cannot support a backtest."],
  ["Choose and save a strategy", "Try a starter, build visual rules, or import a strategy JSON document in the builder and apply it. Valid is not the same as saved: use Save draft to persist the exact document before running. Entry signals open positions; exits, stops and targets close them."],
  ["Validate history", "Choose a date range and check its candles against the setup. Indicators need enough earlier prices to calculate their first signal, and gaps or flagged candles block the run with a stated reason."],
  ["Save, review and run", "Confirm the setup summary shows a selected market, a saved or starter strategy and validated history. Review starting capital, risk and trading costs, then run the backtest simulation."],
  ["Understand results", "Total return measures the change in capital. Maximum drawdown is the largest fall from a peak. Profit factor divides gross gains by gross losses. Check fees and each trade’s net outcome in the ledger."],
] as const;

export function QuickGuide({ onStage, results = false }: { onStage?: (stage: number) => void; results?: boolean }): ReactElement | null {
  const [stored, write] = usePreference(GUIDE_KEY, "0");
  const [fallback, setFallback] = useState<string | null>(null);
  const value = fallback ?? stored;
  if (value === "skipped" || value === "complete") return null;
  const index = results ? 5 : /^[0-5]$/.test(value) ? Number(value) : 0;
  const [title, body] = GUIDE[index]!;
  function update(next: string): void {
    write(next);
    setFallback(readPreference(GUIDE_KEY, "") === next ? null : next);
    if (/^[1-4]$/.test(next)) onStage?.(Number(next) - 1);
  }
  return <section aria-label="Quick guide" className="flex min-w-0 flex-wrap items-center justify-between gap-x-5 gap-y-2 rounded-panel border border-accent-line bg-accent-soft px-4 py-3">
    <div aria-live="polite" className="min-w-0 flex-[1_1_26rem]">
      <h2 className="flex flex-wrap items-center gap-2 text-sm font-semibold"><HugeiconsIcon icon={InformationCircleIcon} size={18} className="text-accent" aria-hidden />{title}<span className="tnum font-normal text-muted">{index + 1} / 6</span></h2>
      <p className="mt-1 max-w-prose text-sm leading-5 text-muted">{body}</p>
    </div>
    <div className="flex flex-wrap items-center gap-1">
      {index > 0 && !results ? <Button variant="quiet" className="px-2" onClick={() => update(String(index - 1))}>Previous tip</Button> : null}
      {index < 5 ? <Button variant="quiet" className="px-3" onClick={() => update("skipped")}>Skip guide</Button> : null}
      <Button className="text-accent" onClick={() => update(index === 5 ? "complete" : String(index + 1))}>{index === 0 ? "Start guide" : index === 5 ? "Finish guide" : "Next tip"}</Button>
    </div>
  </section>;
}

export function GuideSettings(): ReactElement {
  const [value, update] = usePreference(GUIDE_KEY, "0");
  return <section className="workflow-panel flex flex-wrap items-center justify-between gap-4">
    <div className="space-y-1"><h2 className="text-base font-semibold">Getting started</h2>
      <p className="max-w-prose text-sm leading-5 text-muted">Follow the Lab guide or practise reading generated candles in a synthetic demonstration.</p></div>
    <div className="flex flex-wrap items-center gap-x-4 text-sm font-medium text-accent">
      {/^[1-5]$/.test(value) ? <Link className="inline-flex min-h-11 items-center hover:underline" href="/lab">Resume guide</Link> : null}
      <Link className="inline-flex min-h-11 items-center hover:underline" href="/lab" onClick={() => update("0")}>Restart guide</Link>
      <Link className="inline-flex min-h-11 items-center hover:underline" href="/synthetic">Try synthetic demo</Link>
    </div>
  </section>;
}
