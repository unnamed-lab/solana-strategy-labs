import type { ReactElement } from "react";
import { StrategyBuilder } from "@/components/strategies/strategy-builder";
import { DatasetWindowSchema } from "@/lib/contract/dataset";
import { ApiClientError, apiMode, getIndicators, getPools, getRiskPresets } from "@/lib/api/client";

export const dynamic = "force-dynamic";

export default async function BuilderPage({ searchParams }: {
  searchParams: Promise<{ edit?: string; pool?: string; starter?: string; interval?: string; section?: string; start?: string; end?: string; capital?: string }>;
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
  const range = DatasetWindowSchema.safeParse({ start: Number(params.start), end: Number(params.end) });
  const capital = Number(params.capital);
  return <StrategyBuilder key={JSON.stringify(params)} initialCapital={!params.edit && capital > 0 && capital <= 10_000_000 ? capital : undefined} initialWindow={range.success ? { start: range.data.start, end: range.data.end } : undefined} starter={params.starter} initialInterval={params.interval} initialSection={params.section} pools={loaded.pools.pools} presets={loaded.presets.presets} catalogue={loaded.catalogue.indicators}
    mode={apiMode()} savedId={params.edit ?? null} initialPool={params.pool ?? ""} />;
}

async function loadBuilderData() {
  // The ranked pools scan can outrun the hosted pool budget and time out.
  // Pool choices are only a prefill here (the Lab picks its pool separately),
  // so degrade to an empty list instead of failing the whole builder.
  const pools = await getPools({ ranked: true }, AbortSignal.timeout(8_000)).catch(
    () => ({ pools: [] }) as Awaited<ReturnType<typeof getPools>>,
  );
  const [presets, catalogue] = await Promise.all([getRiskPresets(), getIndicators()]);
  return { pools, presets, catalogue };
}
