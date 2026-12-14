"use client";

import { useEffect, useId, useRef } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { Cancel01Icon } from "@hugeicons/core-free-icons";

/*
 * Modal surfaces use the native dialog element, so the browser owns the focus
 * trap, the inert background, Escape and focus restoration. The component only
 * keeps the open state in step with React and locks the page scroll while a
 * modal is up.
 */

interface OverlayProps {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
  /** Tailwind width classes. The drawer ignores it and fills its edge. */
  widthClass?: string;
  /** Extra classes on the dialog element. */
  className?: string;
}

function useModal(
  open: boolean,
  onClose: () => void,
  dialog: React.RefObject<HTMLDialogElement | null>,
) {
  const closing = useRef(false);

  useEffect(() => {
    const node = dialog.current;
    if (node === null) return;
    if (open && !node.open) {
      node.showModal();
      return;
    }
    if (!open && node.open) {
      closing.current = true;
      node.close();
    }
  }, [open, dialog]);

  useEffect(() => {
    if (!open) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previous;
    };
  }, [open]);

  function handleClose() {
    if (closing.current) {
      closing.current = false;
      return;
    }
    onClose();
  }

  return handleClose;
}

function Frame({
  open,
  onClose,
  title,
  description,
  children,
  footer,
  className,
}: OverlayProps) {
  const dialog = useRef<HTMLDialogElement | null>(null);
  const titleId = useId();
  const descriptionId = useId();
  const handleClose = useModal(open, onClose, dialog);

  return (
    <dialog
      ref={dialog}
      aria-labelledby={titleId}
      aria-describedby={description === undefined ? undefined : descriptionId}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClose={handleClose}
      onClick={(event) => {
        if (event.target === dialog.current) onClose();
      }}
      className={className}
    >
      <div className="flex max-h-[inherit] min-h-0 flex-col">
        <header className="flex items-start justify-between gap-4 border-b border-line px-5 py-4">
          <div className="min-w-0">
            <h2 id={titleId} className="text-[15px] font-medium tracking-[-0.005em] text-ink">
              {title}
            </h2>
            {description === undefined ? null : (
              <p id={descriptionId} className="mt-1 max-w-[56ch] text-[12px] leading-5 text-muted">
                {description}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="grid size-11 shrink-0 place-items-center rounded-md text-muted hover:bg-surface-3 hover:text-ink focus-visible:outline-2 focus-visible:outline-accent"
          >
            <HugeiconsIcon icon={Cancel01Icon} size={16} />
          </button>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">{open ? children : null}</div>

        {footer === undefined ? null : (
          <footer className="border-t border-line px-5 py-3">{footer}</footer>
        )}
      </div>
    </dialog>
  );
}

export function Dialog({
  open,
  onClose,
  title,
  description,
  children,
  footer,
  widthClass = "w-[min(94vw,var(--dialog-width))]",
}: OverlayProps) {
  return (
    <Frame
      open={open}
      onClose={onClose}
      title={title}
      description={description}
      footer={footer}
      className={[
        "overlay-dialog fixed inset-0 m-auto max-h-[min(88vh,780px)] max-w-none overflow-hidden rounded-card border border-line-strong bg-surface p-0 text-ink shadow-2xl shadow-black/70",
        "backdrop:bg-[rgba(2,8,5,0.74)] backdrop:backdrop-blur-[2px]",
        widthClass,
      ].join(" ")}
    >
      {children}
    </Frame>
  );
}

export function Drawer({
  open,
  onClose,
  title,
  description,
  children,
  footer,
}: OverlayProps) {
  return (
    <Frame
      open={open}
      onClose={onClose}
      title={title}
      description={description}
      footer={footer}
      className={[
        "overlay-drawer fixed inset-y-0 right-0 left-auto m-0 h-full max-h-none w-full max-w-none border-0 border-l border-line-strong bg-surface p-0 text-ink shadow-2xl shadow-black/70 sm:w-[min(92vw,520px)]",
        "backdrop:bg-[rgba(2,8,5,0.66)] backdrop:backdrop-blur-[1px]",
      ].join(" ")}
    >
      {children}
    </Frame>
  );
}
