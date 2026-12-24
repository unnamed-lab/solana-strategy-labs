"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { HugeiconsIcon, type IconSvgElement } from "@hugeicons/react";
import {
  ArrowLeft01Icon,
  ArrowRight01Icon,
  ChartCandlestickIcon,
  ChartLineIcon,
  Coins01Icon,
  FileChartLineIcon,
  FunctionIcon,
  Settings01Icon,
  TestTube01Icon,
} from "@hugeicons/core-free-icons";

import { BrandMark } from "./brand-mark";
import { WalletAccess } from "./wallet-access";
import { SolanaMark } from "@/components/ui/token-icon";

/*
 * The rail has two real widths, and the content column reflows into whichever
 * one is active. Collapsing hides labels and shrinks the rail; it never hides a
 * label while reserving the old width.
 *
 * Below 1180px the rail is replaced by a bottom bar, which is the equivalent
 * navigation for a narrow viewport and keeps every route one tap away.
 */

interface Item {
  label: string;
  icon: IconSvgElement;
  href: string;
}

const ITEMS: readonly Item[] = [
  { label: "Lab", icon: ChartCandlestickIcon, href: "/lab" },
  { label: "Runs", icon: ChartLineIcon, href: "/runs" },
  { label: "Strategies", icon: FunctionIcon, href: "/strategies" },
  { label: "Universe", icon: Coins01Icon, href: "/universe" },
  { label: "Model Lab", icon: TestTube01Icon, href: "/model-lab" },
  { label: "Reports", icon: FileChartLineIcon, href: "/reports" },
  { label: "Settings", icon: Settings01Icon, href: "/settings" },
];

export const SIDEBAR_WIDTH = { expanded: 208, collapsed: 72 } as const;

function Tip({ label, show }: { label: string; show: boolean }) {
  if (!show) return null;
  return (
    <span
      role="tooltip"
      className="pointer-events-none absolute left-[calc(100%+10px)] top-1/2 z-50 -translate-y-1/2 whitespace-nowrap rounded-md border border-line-strong bg-surface-2 px-2 py-1 text-[11px] font-normal text-ink opacity-0 shadow-lg transition-opacity duration-150 group-hover:opacity-100 group-focus-visible:opacity-100"
    >
      {label}
    </span>
  );
}

export function Sidebar({
  collapsed,
  onToggle,
  replay = false,
}: {
  collapsed: boolean;
  onToggle: () => void;
  replay?: boolean;
}) {
  const pathname = usePathname();
  const width = collapsed ? SIDEBAR_WIDTH.collapsed : replay ? 211 : SIDEBAR_WIDTH.expanded;

  return (
    <aside
      id="primary-rail"
      aria-label="Primary"
      style={{ width }}
      className="fixed inset-y-0 left-0 z-40 hidden flex-col border-r border-line bg-sidebar px-3 py-6 transition-[width] duration-200 ease-out motion-reduce:transition-none min-[1180px]:flex"
    >
      <Link
        href="/lab"
        aria-label="Strategy Lab home"
        className={[
          "flex items-center rounded-md py-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60",
          collapsed ? "justify-center px-0" : "gap-2.5 px-2",
        ].join(" ")}
      >
        <BrandMark className="h-8 w-8 shrink-0" />
        {collapsed ? null : (
          <span className="min-w-0">
            <span className="block text-base font-semibold leading-tight tracking-[-0.01em] text-ink">
              Strategy Lab
            </span>
            <span className="mt-1 flex items-center gap-1 text-xs leading-tight text-faint">
              <SolanaMark size={10} />
              Solana Research
            </span>
          </span>
        )}
      </Link>

      <nav aria-label="Workspace" className="mt-8 flex flex-col gap-1.5">
        {ITEMS.map((item) => {
          const active = pathname === item.href || pathname.startsWith(`${item.href}/`) || (pathname === "/synthetic" && item.href === "/lab");
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? "page" : undefined}
              aria-label={collapsed ? item.label : undefined}
              className={[
                "group relative flex min-h-11 items-center rounded-input text-sm transition-colors",
                collapsed ? "justify-center px-0" : "gap-3 px-3",
                active
                  ? "bg-accent-soft font-semibold text-accent"
                  : "text-muted hover:bg-surface hover:text-ink",
              ].join(" ")}
            >
              <HugeiconsIcon
                icon={item.icon}
                size={19}
                strokeWidth={1.7}
                className={active ? "text-accent" : "text-faint"}
                aria-hidden
              />
              {collapsed ? null : item.label}
              <Tip label={item.label} show={collapsed} />
            </Link>
          );
        })}
      </nav>

      <div className="mt-auto mb-10">
        <div className="mb-2">
          <WalletAccess collapsed={collapsed} />
        </div>
        <button
          type="button"
          onClick={onToggle}
          aria-expanded={!collapsed}
          aria-controls="primary-rail"
          aria-label={collapsed ? "Expand the sidebar" : "Collapse the sidebar"}
          className={[
            "group relative flex min-h-11 w-full items-center rounded-input border border-line bg-surface text-sm text-muted transition-colors hover:text-ink",
            collapsed ? "justify-center px-0" : "flex-row-reverse justify-between gap-2 px-3",
          ].join(" ")}
        >
          <HugeiconsIcon
            icon={collapsed ? ArrowRight01Icon : ArrowLeft01Icon}
            size={15}
            strokeWidth={1.8}
            aria-hidden
          />
          {collapsed ? null : "Collapse sidebar"}
          <Tip label="Expand the sidebar" show={collapsed} />
        </button>
      </div>
    </aside>
  );
}

export function MobileNav() {
  const pathname = usePathname();

  return (
    <nav
      aria-label="Primary"
      className="fixed inset-x-0 bottom-0 z-50 flex items-stretch border-t border-line bg-sidebar pb-[env(safe-area-inset-bottom)] min-[1180px]:hidden"
    >
      {ITEMS.map((item) => {
        const active = pathname === item.href || pathname.startsWith(`${item.href}/`) || (pathname === "/synthetic" && item.href === "/lab");
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={[
              "flex min-w-0 flex-1 flex-col items-center gap-1 py-2.5 text-[10px] sm:text-xs focus-visible:outline-offset-[-3px]",
              active ? "text-accent" : "text-faint",
            ].join(" ")}
          >
            <HugeiconsIcon icon={item.icon} size={19} strokeWidth={1.7} aria-hidden />
            {item.label}
          </Link>
        );
      })}
      <div className="flex min-w-0 flex-1 items-center px-1">
        <WalletAccess collapsed />
      </div>
    </nav>
  );
}
