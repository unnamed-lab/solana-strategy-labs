import type { Metadata } from "next";

import { UniverseScreen } from "@/components/universe/universe-screen";
import { loadUniverse } from "@/lib/view/load";

export const metadata: Metadata = {
  title: "Universe",
};

export const dynamic = "force-dynamic";

export default async function UniversePage() {
  const bundle = await loadUniverse();
  return <UniverseScreen {...bundle} />;
}
