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
  const [{ runs }, params] = await Promise.all([loadRuns(), searchParams]);
  return (
    <StrategiesScreen
      groups={groupStrategies(runs)}
      initialHash={params.strategy ?? null}
    />
  );
}
