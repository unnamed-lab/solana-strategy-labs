import { Homepage } from "@/components/marketing/homepage";
import { getMarketingDemo } from "@/lib/marketing/demo-server";
import { marketingMetadata } from "@/lib/marketing/metadata";

export const metadata = marketingMetadata("Test your strategy before you risk capital", "Build rule-based strategies, test them against cached Solana DEX history and replay recorded trades. Inspect costs and risk. Simulation only.", "/");

export default async function Page(): Promise<React.JSX.Element> {
  return <Homepage demo={await getMarketingDemo()} />;
}
