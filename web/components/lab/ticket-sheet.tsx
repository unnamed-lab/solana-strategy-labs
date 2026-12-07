"use client";

import { useEffect, useRef } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { Cancel01Icon } from "@hugeicons/core-free-icons";

/**
 * Below 1440px the ticket becomes a bottom sheet. It is a real dialog: focus
 * moves in, Escape closes it, and the page behind it does not scroll.
 */
export function TicketSheet({
  open,
  onClose,
  children,
}: {
  open: boolean;
  onClose: () => void;
  children: React.ReactNode;
}) {
  const closeRef = useRef<HTMLButtonElement | null>(null);
  const close = useRef(onClose);

  useEffect(() => {
    close.current = onClose;
  }, [onClose]);

  useEffect(() => {
    if (!open) return;

    closeRef.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") close.current();
    };
    window.addEventListener("keydown", onKey);

    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = previous;
    };
  }, [open]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 2xl:hidden">
      <button
        type="button"
        aria-label="Close the strategy ticket"
        onClick={onClose}
        className="absolute inset-0 bg-bg/75"
      />

      <div
        role="dialog"
        aria-modal="true"
        aria-label="Strategy ticket"
        className="sheet-in absolute inset-x-0 bottom-0 top-12 flex flex-col overflow-y-auto rounded-t-card border-t border-line-strong bg-bg px-3 pb-6 pt-3 scroll-slim sm:top-20 sm:px-4"
      >
        <div className="mb-2 flex items-center justify-between">
          <p className="text-[11px] font-medium text-muted">Strategy ticket</p>
          <button
            ref={closeRef}
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="inline-flex size-9 items-center justify-center rounded-full border border-line bg-surface-2 text-muted transition-colors hover:text-ink"
          >
            <HugeiconsIcon icon={Cancel01Icon} size={15} strokeWidth={1.8} />
          </button>
        </div>

        {children}
      </div>
    </div>
  );
}
