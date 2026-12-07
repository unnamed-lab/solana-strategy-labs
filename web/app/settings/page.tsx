import type { Metadata } from "next";

import { SettingsScreen } from "@/components/settings/settings-screen";
import { getRiskPresets } from "@/lib/api/client";
import { groupStrategies, loadRuns, loadUniverse } from "@/lib/view/load";

export const metadata: Metadata = {
  title: "Settings",
};

export const dynamic = "force-dynamic";

export default async function SettingsPage() {
  const [{ runs, mode }, { universe, series }, presetsDocument] = await Promise.all([
    loadRuns(),
    loadUniverse(),
    getRiskPresets(),
  ]);

  const strategies = groupStrategies(runs);
  const firstRun = runs.reduce<number | null>(
    (oldest, run) => (oldest === null || run.createdAt < oldest ? run.createdAt : oldest),
    null,
  );
  const bars = Object.values(series).reduce((total, view) => total + view.candles.length, 0);

  return (
    <SettingsScreen
      mode={mode}
      counts={{
        runs: runs.length,
        strategies: strategies.length,
        pools: universe.pools.length,
        alive: universe.pools.filter((pool) => pool.status === "alive").length,
        dead: universe.pools.filter((pool) => pool.status === "dead").length,
        series: Object.keys(series).length,
        bars,
        anchored: runs.filter((run) => run.anchored).length,
        succeeded: runs.filter((run) => run.status === "succeeded").length,
        riskEvents: runs.reduce((total, run) => total + run.riskEvents.length, 0),
        trades: runs.reduce((total, run) => total + run.trades, 0),
      }}
      engineVersion={runs[0]?.engineVersion ?? null}
      timeframe={runs[0]?.timeframe ?? null}
      firstRunAt={firstRun}
      presets={presetsDocument.presets}
      env={{
        coingecko: Boolean(process.env.COINGECKO_API_KEY),
        rpc: Boolean(process.env.SOLANA_RPC_URL),
        network: process.env.SOLANA_NETWORK ?? null,
        siws: Boolean(process.env.SIWS_DOMAIN),
      }}
    />
  );
}
