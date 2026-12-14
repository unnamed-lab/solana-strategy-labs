import type { Metadata } from "next";
import { Suspense, type ReactElement } from "react";

import { UniverseScreen } from "@/components/universe/universe-screen";

export const metadata: Metadata = {
  title: "Universe",
};

export const dynamic = "force-dynamic";

async function pageOpenTime(): Promise<number> { return Math.floor(Date.now() / 1000); }

export default async function UniversePage(): Promise<ReactElement> {
  const openedAt = await pageOpenTime();
  return <Suspense fallback={<p role="status" className="text-muted">Loading Universe…</p>}><UniverseScreen openedAt={openedAt} /></Suspense>;
}
