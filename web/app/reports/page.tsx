import type { Metadata } from "next";

import { ReportsScreen } from "@/components/reports/reports-screen";
import { loadRuns } from "@/lib/view/load";

export const metadata: Metadata = {
  title: "Reports",
};

export const dynamic = "force-dynamic";

export default async function ReportsPage({
  searchParams,
}: {
  searchParams: Promise<{ run?: string }>;
}) {
  const params = await searchParams;
  const { runs, mode } = await loadRuns({ selectedId: params.run });
  return <ReportsScreen key={params.run ?? "latest"} runs={runs.filter(run => run.status === "succeeded")} mode={mode} initialRunId={params.run ?? null} />;
}
