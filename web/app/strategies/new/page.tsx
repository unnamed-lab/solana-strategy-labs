import type { ReactElement } from "react";
import { StrategyBuilder } from "@/components/strategies/strategy-builder";
import { ApiClientError, apiMode, getIndicators, getPools, getRiskPresets } from "@/lib/api/client";

export const dynamic = "force-dynamic";

export default async function BuilderPage({ searchParams }: {
  searchParams: Promise<{ edit?: string; pool?: string }>;
}): Promise<ReactElement> {
  const params = await searchParams;
  let loaded: Awaited<ReturnType<typeof loadBuilderData>>;
  try {
    loaded = await loadBuilderData();
  } catch (error) {
    return <section className="space-y-4 rounded-card border border-line bg-surface p-6">
      <h1 className="text-xl font-medium text-ink">Strategy Builder is unavailable</h1>
      <p role="alert" className="text-sm text-muted">{error instanceof ApiClientError ? error.message : "The data service could not supply the pool catalogue. No example data has been substituted."}</p>
      <a href="/strategies/new" className="inline-flex min-h-11 items-center text-sm text-accent focus-visible:outline-2 focus-visible:outline-accent">Retry builder</a>
    </section>;
  }
  return <StrategyBuilder pools={loaded.pools.pools} presets={loaded.presets.presets} catalogue={loaded.catalogue.indicators}
    mode={apiMode()} savedId={params.edit ?? null} initialPool={params.pool ?? ""} />;
}

async function loadBuilderData() {
  const [pools, presets, catalogue] = await Promise.all([getPools({ ranked: true }), getRiskPresets(), getIndicators()]);
  return { pools, presets, catalogue };
}
