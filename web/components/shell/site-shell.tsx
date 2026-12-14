"use client";

import type { ReactNode } from "react";
import { usePathname } from "next/navigation";

import { MarketingFooter } from "@/components/marketing/marketing-footer";
import { MarketingHeader } from "@/components/marketing/marketing-header";
import { MarketingMotion } from "@/components/marketing/marketing-motion";
import { isMarketingPath } from "@/lib/marketing/routes";

import { AppShell } from "./app-shell";
import { PreferencesBridge } from "./preferences-bridge";

export function SiteShell({ children }: { children: ReactNode }): React.JSX.Element {
  const pathname = usePathname();
  if (!isMarketingPath(pathname)) {
    return <AppShell><main id="content">{children}</main></AppShell>;
  }
  return (
    <div className="marketing">
      <PreferencesBridge />
      <MarketingMotion />
      <MarketingHeader />
      <main id="content">{children}</main>
      <MarketingFooter />
    </div>
  );
}
