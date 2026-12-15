"use client";

import { useState, type ReactElement } from "react";

import { Button } from "@/components/ui/primitives";
import { PoolDetailSchema } from "@/lib/contract/discovery";
import { useResearchResource } from "@/lib/lab/use-research-resource";
import { validateLabHandoff, type LabPoolHints } from "@/lib/universe/handoff";

import { PoolChart } from "./pool-chart";

export function LabMarketPreview({ hints }: { hints: LabPoolHints }): ReactElement {
  const resource = useResearchResource(hints.pool ? `/api/universe/pools/${encodeURIComponent(hints.pool)}` : null, PoolDetailSchema);
  const [open, setOpen] = useState(false);
  if (resource.resource.kind === "loading") return <p role="status" className="text-sm text-muted">Resolving the Universe pool selection…</p>;
  if (resource.resource.kind === "error") return <div role="alert" className="space-y-2"><p className="text-sm text-warn">Selected Universe pool unavailable. No unrelated market or fixture has been selected.</p><Button onClick={resource.retry}>Retry selected pool</Button></div>;
  let resolved: ReturnType<typeof validateLabHandoff>;
  try { resolved = validateLabHandoff(hints, resource.resource.data.pool); }
  catch { return <p role="alert" className="text-sm text-warn">Pool identity or source does not match the Universe selection. Return to Universe and choose the pool again.</p>; }
  const pool = resolved.pool;
  return <section className="min-w-0 space-y-3 rounded-card border border-line bg-surface p-4" aria-label="Market carried from Universe">
    <h2 className="font-medium text-ink">Selected from Universe: {pool.name ?? pool.address}</h2>
    <p className="text-sm text-muted">Solana · {pool.dex_name ?? pool.dex_id ?? "Unknown DEX"} · {resolved.timeframe} preview · CoinGecko pool OHLCV</p>
    <p className="break-all font-mono text-xs text-muted">{pool.address}</p>
    <p className="text-xs leading-5 text-muted">Preview interval does not change saved strategy rules. Research still requires exact native history, provenance and warm-up validation below.</p>
    <Button onClick={() => setOpen((value) => !value)} aria-expanded={open}>{open ? "Close selected-market preview" : "Inspect selected-market preview"}</Button>
    {open ? <PoolChart poolId={pool.pool_id} label={pool.name ?? pool.address} timeframe={resolved.timeframe} /> : null}
  </section>;
}
