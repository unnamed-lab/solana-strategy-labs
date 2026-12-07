"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import {
  Cancel01Icon,
  ChevronDownIcon,
  Notification03Icon,
  Settings01Icon,
} from "@hugeicons/core-free-icons";

/*
 * The page header is part of the content column, not a global bar: the title
 * and the one-line description sit at the top-left, and the simulation badge,
 * notifications and the session avatar sit at the top-right on every screen.
 *
 * Both popovers dismiss on Escape and on a click outside, because a control
 * that opens and cannot be closed is worse than no control.
 */

function useDismiss(onClose: () => void) {
  const ref = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    function onPointer(event: MouseEvent) {
      if (ref.current !== null && !ref.current.contains(event.target as Node)) onClose();
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [onClose]);

  return ref;
}

function SimulationPill() {
  return (
    <span className="inline-flex h-8 items-center gap-1.5 rounded-full border border-accent-line bg-accent-soft px-2.5 text-[11px] font-medium text-ink min-[720px]:h-9 min-[720px]:gap-2 min-[720px]:px-3.5 min-[720px]:text-[12.5px]">
      <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-accent" />
      Simulation only
    </span>
  );
}

function Notifications() {
  const [open, setOpen] = useState(false);
  const ref = useDismiss(() => setOpen(false));

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        aria-label="Notifications"
        className="grid h-9 w-9 place-items-center rounded-full border border-line bg-surface text-muted transition-colors hover:text-ink"
      >
        <HugeiconsIcon icon={Notification03Icon} size={17} strokeWidth={1.7} />
      </button>

      {open ? (
        <div className="rise-in absolute right-0 top-11 z-50 w-[300px] overflow-hidden rounded-[14px] border border-line bg-surface shadow-2xl shadow-black/50">
          <div className="flex items-center justify-between border-b border-line px-4 py-3">
            <p className="text-[13px] font-medium text-ink">Notifications</p>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close notifications"
              className="text-faint hover:text-ink"
            >
              <HugeiconsIcon icon={Cancel01Icon} size={15} />
            </button>
          </div>
          <div className="px-4 py-6 text-center">
            <p className="text-[12.5px] text-muted">Nothing yet.</p>
            <p className="mx-auto mt-1 max-w-[220px] text-[11.5px] leading-4 text-faint">
              A finished backtest or a paper session that trips a risk limit will appear here.
            </p>
          </div>
          <Link
            href="/runs"
            className="block border-t border-line px-4 py-2.5 text-center text-[12px] text-accent hover:bg-surface-2"
          >
            View run history
          </Link>
        </div>
      ) : null}
    </div>
  );
}

function SessionMenu() {
  const [open, setOpen] = useState(false);
  const ref = useDismiss(() => setOpen(false));

  return (
    <div className="relative flex items-center gap-1" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        aria-label="Session menu"
        className="grid h-9 w-9 place-items-center rounded-full bg-[linear-gradient(140deg,#5ecf6a,#1f8f4a)] text-[13px] font-semibold text-[#04160c]"
      >
        A
      </button>
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-label="Open session menu"
        className="text-faint hover:text-ink"
      >
        <HugeiconsIcon icon={ChevronDownIcon} size={15} />
      </button>

      {open ? (
        <div className="rise-in absolute right-0 top-11 z-50 w-[248px] overflow-hidden rounded-[14px] border border-line bg-surface shadow-2xl shadow-black/50">
          <div className="border-b border-line px-4 py-3">
            <p className="text-[13px] font-medium text-ink">Anonymous session</p>
            <p className="mt-0.5 text-[11.5px] text-faint">
              No wallet connected. Runs are stored locally.
            </p>
          </div>
          <Link
            href="/settings"
            className="flex items-center gap-2 px-4 py-2.5 text-[12.5px] text-muted hover:bg-surface-2 hover:text-ink"
          >
            <HugeiconsIcon icon={Settings01Icon} size={15} />
            Workspace settings
          </Link>
          <div className="border-t border-line px-4 py-2.5">
            <p className="text-[10.5px] leading-4 text-faint">
              Simulation only. No live orders, no exchange keys.
            </p>
          </div>
        </div>
      ) : null}
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle: string;
  actions?: React.ReactNode;
}) {
  return (
    <header className="flex flex-wrap items-start justify-between gap-4 pb-4">
      <div className="min-w-0">
        <h1 className="text-[30px] font-semibold leading-[36px] tracking-[-0.02em] text-ink">
          {title}
        </h1>
        <p className="mt-0.5 max-w-[80ch] text-[13.5px] leading-5 text-muted">{subtitle}</p>
      </div>

      <div className="flex shrink-0 items-center gap-2.5">
        {actions}
        <SimulationPill />
        <div className="hidden items-center gap-2.5 min-[720px]:flex">
          <Notifications />
          <SessionMenu />
        </div>
      </div>
    </header>
  );
}
