import Link from "next/link";

import { NavLinks, type NavItem } from "./nav-links";
import { SimulationBadge } from "./simulation-badge";

/*
 * Nav grows one item at a time as each screen lands, so no link points at a
 * page that does not exist yet.
 */
const ITEMS: readonly NavItem[] = [{ href: "/lab", label: "Lab" }];

export function TopBar() {
  return (
    <header className="sticky top-0 z-40 border-b border-line bg-bg/90 backdrop-blur">
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center gap-x-6 gap-y-3 px-4 py-3 sm:px-6 md:h-16 md:flex-nowrap md:py-0 lg:px-8">
        <Link href="/lab" className="flex items-baseline gap-2.5 rounded-sm">
          <span className="text-[15px] font-semibold tracking-[-0.01em] text-ink">Strategy Lab</span>
          <span className="hidden text-[11px] text-faint sm:inline">Solana DEX pools</span>
        </Link>

        <div className="order-3 w-full md:order-none md:w-auto">
          <NavLinks items={ITEMS} />
        </div>

        <div className="ml-auto flex items-center gap-2">
          <SimulationBadge />
        </div>
      </div>
    </header>
  );
}
