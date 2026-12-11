import type { ReactElement } from "react";

import { FrozenRun } from "@/components/strategies/frozen-run";
import { getRun, getRunDataset } from "@/lib/api/client";

export const dynamic = "force-dynamic";

export default async function ResearchPage({ params }: { params: Promise<{ id: string }> }): Promise<ReactElement> {
  const { id } = await params;
  const [run, snapshot] = await Promise.all([getRun(id), getRunDataset(id)]);
  return <FrozenRun run={run} snapshot={snapshot} />;
}
