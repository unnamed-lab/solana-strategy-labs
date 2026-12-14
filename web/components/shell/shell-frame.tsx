"use client";

import type { CSSProperties, ReactNode } from "react";
import { usePathname } from "next/navigation";

import { SIDEBAR_COLLAPSED_KEY, usePreference } from "@/lib/prefs";

import { PreferencesBridge } from "./preferences-bridge";
import { MobileNav, SIDEBAR_WIDTH, Sidebar } from "./sidebar";

/*
 * The shell has one source of truth for the rail width. The content column pads
 * by the same value the rail is drawn at, so collapsing the rail genuinely
 * widens the page instead of leaving a reserved gutter.
 *
 * The preference is stored through the existing `sl:` mechanism, so the choice
 * survives navigation and reloads and is included in the settings export.
 */
export function ShellFrame({ children }: { children: ReactNode }) {
  const [collapsedRaw, setCollapsedRaw] = usePreference(SIDEBAR_COLLAPSED_KEY, "0");
  const collapsed = collapsedRaw === "1";
  const replay = /^\/runs\/[^/]+\/replay(?:\/|$)/.test(usePathname());
  const rail = collapsed ? SIDEBAR_WIDTH.collapsed : replay ? 211 : SIDEBAR_WIDTH.expanded;

  return (
    <div className={`workspace relative min-h-screen ${replay ? "replay-workspace" : ""}`} style={{ "--rail": `${rail}px` } as CSSProperties}>
      <PreferencesBridge />
      <Sidebar collapsed={collapsed} replay={replay} onToggle={() => setCollapsedRaw(collapsed ? "0" : "1")} />
      <div className="transition-[padding-left] duration-200 ease-out motion-reduce:transition-none min-[1180px]:pl-[var(--rail)]">
        <div className={`relative mx-auto w-full px-4 pb-24 ${replay ? "max-w-[1800px] pt-4 sm:px-4" : "max-w-[var(--content-max)] pt-5 sm:px-7 sm:pt-7 2xl:px-9"} min-[1180px]:pb-10`}>
          {children}
        </div>
      </div>
      <MobileNav />
    </div>
  );
}
