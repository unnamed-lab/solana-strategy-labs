import type { ReactNode } from "react";

import { PreferencesBridge } from "./preferences-bridge";
import { MobileNav, Sidebar } from "./sidebar";

/*
 * The shell is a fixed 225px rail plus one scrolling column, matching the
 * reference at 1672px. Below 1180px the rail becomes a bottom bar and the
 * content takes the full width.
 */
export function AppShell({ children }: { children: ReactNode }) {
  return (
    <div className="relative min-h-screen">
      <PreferencesBridge />
      <Sidebar />
      <div className="min-[1180px]:pl-[225px]">
        <div className="relative mx-auto w-full max-w-[1800px] px-4 pb-24 pt-4 sm:px-6 min-[1180px]:pb-10">
          {children}
        </div>
      </div>
      <MobileNav />
    </div>
  );
}
