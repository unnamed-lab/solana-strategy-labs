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
  const [{ runs, mode }, params] = await Promise.all([loadRuns(), searchParams]);
  return <ReportsScreen runs={runs} mode={mode} initialRunId={params.run ?? null} />;
}
