"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Cancel01Icon, Menu01Icon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";

import { BrandMark } from "@/components/shell/brand-mark";
import { Dialog } from "@/components/ui/overlay";
import { MARKETING_NAV } from "@/lib/marketing/routes";

export function MarketingHeader(): React.JSX.Element {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const pathname = usePathname();
  function close(): void {
    setOpen(false);
    trigger.current?.focus();
  }
  return (
    <header className="m-header">
      <div className="m-wrap m-header-row">
        <Link href="/" className="m-brand" aria-label="Strategy Labs home">
          <BrandMark className="m-brand-mark" /><span>Strategy Labs</span>
        </Link>
        <nav aria-label="Marketing" className="m-desktop-nav">
          {MARKETING_NAV.map((item) => <Link key={item.href} href={item.href} aria-current={pathname === item.href ? "page" : undefined}>{item.label}</Link>)}
        </nav>
        <div className="m-header-actions">
          <Link href="/lab" prefetch={false} className="m-button m-primary m-header-cta">Open Strategy Lab</Link>
          <button ref={trigger} type="button" className="m-menu-toggle" aria-label="Open navigation" aria-expanded={open} aria-controls="marketing-mobile-nav" onClick={() => setOpen(true)}>
            <HugeiconsIcon icon={open ? Cancel01Icon : Menu01Icon} size={22} aria-hidden />
          </button>
        </div>
      </div>
      <Dialog open={open} onClose={close} title="Strategy Labs navigation" widthClass="w-[min(94vw,560px)]">
        <nav id="marketing-mobile-nav" aria-label="Mobile marketing" className="m-mobile-nav">
          {MARKETING_NAV.map((item) => <Link key={item.href} href={item.href} aria-current={pathname === item.href ? "page" : undefined} onClick={close}>{item.label}</Link>)}
          <Link href="/historical-replay" onClick={close}>Historical replay</Link>
          <Link href="/research-methodology" onClick={close}>Research methodology</Link>
          <Link href="/access" onClick={close}>Access this build</Link>
          <Link href="/lab" prefetch={false} className="m-button m-primary" onClick={close}>Open Strategy Lab</Link>
        </nav>
      </Dialog>
    </header>
  );
}
