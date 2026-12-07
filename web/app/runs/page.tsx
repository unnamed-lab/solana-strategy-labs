import type { Metadata } from "next";

import { RunsScreen } from "@/components/runs/runs-screen";
import { loadRuns } from "@/lib/view/load";

export const metadata: Metadata = {
  title: "Runs",
};

export const dynamic = "force-dynamic";

export default async function RunsPage() {
  const { runs, mode } = await loadRuns();
  return <RunsScreen runs={runs} mode={mode} />;
}
