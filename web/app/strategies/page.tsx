import type { Metadata } from "next";

import { StrategiesScreen } from "@/components/strategies/strategies-screen";
import { groupStrategies, loadRuns } from "@/lib/view/load";

export const metadata: Metadata = {
  title: "Strategies",
};

export const dynamic = "force-dynamic";

export default async function StrategiesPage({
  searchParams,
}: {
  searchParams: Promise<{ strategy?: string }>;
}) {
  const [{ runs, mode, truncated }, params] = await Promise.all([loadRuns({ riskEvents: false }), searchParams]);
  return (
    <StrategiesScreen
      groups={groupStrategies(runs)}
      mode={mode}
      initialHash={params.strategy ?? null}
      runsTruncated={truncated}
    />
  );
}
