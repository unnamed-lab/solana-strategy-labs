"use client";

import { useEffect, useRef } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { Cancel01Icon } from "@hugeicons/core-free-icons";

/**
 * Below the side-panel breakpoint the ticket becomes a bottom sheet. It is a
 * real dialog: focus moves in, Escape closes it, and the page behind it does
 * not scroll. The sheet owns the frame only; the ticket owns its own header.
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
    <div className="fixed inset-0 z-50 min-[1360px]:hidden">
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
        className="sheet-in absolute inset-x-0 bottom-0 top-12 flex min-h-0 flex-col overflow-hidden rounded-t-card border-t border-line-strong bg-bg px-3 pb-6 pt-3 sm:top-20 sm:px-4"
      >
        <div className="mx-auto mb-2 flex w-full max-w-[560px] items-center justify-end">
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

        <div className="mx-auto flex min-h-0 w-full max-w-[560px] flex-1 flex-col">{children}</div>
      </div>
    </div>
  );
}
