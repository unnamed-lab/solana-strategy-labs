"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export interface NavItem {
  href: string;
  label: string;
}

export function NavLinks({ items }: { items: readonly NavItem[] }) {
  const pathname = usePathname();

  return (
    <nav
      aria-label="Sections"
      className="inline-flex w-full items-center gap-1 rounded-full border border-line bg-surface p-1 sm:w-auto"
    >
      {items.map((item) => {
        const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={[
              "flex-1 whitespace-nowrap rounded-full px-4 py-1.5 text-center text-[13px] font-medium transition-colors sm:flex-none",
              active
                ? "bg-surface-3 text-ink"
                : "text-muted hover:bg-surface-2 hover:text-ink",
            ].join(" ")}
          >
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}
