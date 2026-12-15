import type { Metadata } from "next";
import type { ReactElement } from "react";

import { MarketBrowser } from "@/components/markets/market-browser";

export const metadata: Metadata = { title: "Markets" };

export const dynamic = "force-dynamic";

export default function MarketsPage(): ReactElement {
  return <MarketBrowser />;
}
