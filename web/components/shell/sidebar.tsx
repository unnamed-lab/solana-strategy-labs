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
  InformationCircleIcon,
  Settings01Icon,
} from "@hugeicons/core-free-icons";

import { BrandMark } from "./brand-mark";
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
  { label: "Reports", icon: FileChartLineIcon, href: "/reports" },
  { label: "Settings", icon: Settings01Icon, href: "/settings" },
];

export const SIDEBAR_WIDTH = { expanded: 225, collapsed: 76 } as const;

function WaveArt() {
  return (
    <svg viewBox="0 0 200 70" aria-hidden className="mt-3 block w-full">
      <defs>
        <linearGradient id="wave-fill" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#8ff03f" stopOpacity="0.55" />
          <stop offset="60%" stopColor="#2fbb63" stopOpacity="0.28" />
          <stop offset="100%" stopColor="#1d7a4a" stopOpacity="0.05" />
        </linearGradient>
      </defs>
      <path
        d="M0 54c22-3 34 6 54 4s30-16 50-14 32 15 52 11 30-13 44-16v31H0Z"
        fill="url(#wave-fill)"
      />
      <path
        d="M0 54c22-3 34 6 54 4s30-16 50-14 32 15 52 11 30-13 44-16"
        fill="none"
        stroke="#a9ef4a"
        strokeOpacity="0.55"
        strokeWidth="1.2"
      />
      <path
        d="M0 62c26-6 40 4 62 2s30-12 50-11 32 12 52 9 26-9 36-12"
        fill="none"
        stroke="#2fbb63"
        strokeOpacity="0.5"
        strokeWidth="1"
      />
    </svg>
  );
}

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
      className="fixed inset-y-0 left-0 z-40 hidden flex-col border-r border-line bg-sidebar px-3 py-4 transition-[width] duration-200 ease-out motion-reduce:transition-none min-[1180px]:flex"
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
            <span className="block text-[15px] font-semibold leading-tight tracking-[-0.01em] text-ink">
              Strategy Lab
            </span>
            <span className="flex items-center gap-1 text-[10.5px] leading-tight text-faint">
              <SolanaMark size={10} />
              Solana Research
            </span>
          </span>
        )}
      </Link>

      <nav className="mt-8 flex flex-col gap-0.5">
        {ITEMS.map((item) => {
          const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? "page" : undefined}
              aria-label={collapsed ? item.label : undefined}
              className={[
                "group relative flex h-10 items-center rounded-[10px] text-[13.5px] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60",
                collapsed ? "justify-center px-0" : "gap-3 px-3",
                active
                  ? "bg-[linear-gradient(90deg,rgba(169,239,74,0.16),rgba(169,239,74,0.03))] font-medium text-accent"
                  : "text-muted hover:bg-surface hover:text-ink",
              ].join(" ")}
            >
              {active ? (
                <span aria-hidden className="absolute inset-y-2 left-0 w-[3px] rounded-full bg-accent" />
              ) : null}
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

      <div className="mt-auto">
        {collapsed ? (
          <div className="group relative mb-2 flex justify-center">
            <span className="grid h-9 w-9 place-items-center rounded-full border border-accent-line bg-accent-soft text-accent">
              <HugeiconsIcon icon={InformationCircleIcon} size={16} strokeWidth={1.8} aria-hidden />
            </span>
            <Tip label="Simulation only" show />
          </div>
        ) : (
          <div className="mb-2 overflow-hidden rounded-[14px] border border-line bg-[linear-gradient(180deg,rgba(169,239,74,0.06),rgba(255,255,255,0.01))] px-3.5 pb-0 pt-3.5">
            <div className="flex items-center justify-between gap-2">
              <p className="text-[12.5px] font-semibold text-accent">Simulation only</p>
              <HugeiconsIcon icon={InformationCircleIcon} size={15} className="text-faint" aria-hidden />
            </div>
            <p className="mt-1.5 text-[11px] leading-[1.5] text-muted">
              Backtest, validate and research leveraged strategies on Solana DEX pools.
            </p>
            <WaveArt />
          </div>
        )}

        <button
          type="button"
          onClick={onToggle}
          aria-expanded={!collapsed}
          aria-controls="primary-rail"
          aria-label={collapsed ? "Expand the sidebar" : "Collapse the sidebar"}
          className={[
            "group relative flex h-9 w-full items-center rounded-[10px] border border-line bg-surface-2 text-[12px] text-muted transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60",
            collapsed ? "justify-center px-0" : "gap-2 px-3",
          ].join(" ")}
        >
          <HugeiconsIcon
            icon={collapsed ? ArrowRight01Icon : ArrowLeft01Icon}
            size={15}
            strokeWidth={1.8}
            aria-hidden
          />
          {collapsed ? null : "Collapse"}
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
      className="fixed inset-x-0 bottom-0 z-50 flex items-stretch border-t border-line bg-sidebar/95 backdrop-blur min-[1180px]:hidden"
    >
      {ITEMS.map((item) => {
        const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={[
              "flex flex-1 flex-col items-center gap-1 py-2 text-[10px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent/60",
              active ? "text-accent" : "text-faint",
            ].join(" ")}
          >
            <HugeiconsIcon icon={item.icon} size={19} strokeWidth={1.7} aria-hidden />
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}
