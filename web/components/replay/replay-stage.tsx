"use client";

import { useCallback, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";

import { Dialog } from "@/components/ui/overlay";

/** Move one persistent chart host, rather than rendering a second canvas in a modal. */
export function ReplayStage({ expanded, onClose, children }: {
  expanded: boolean;
  onClose: () => void;
  children: ReactNode;
}): React.JSX.Element {
  const inline = useRef<HTMLDivElement | null>(null);
  const element = useRef<HTMLDivElement | null>(null);
  const [container, setContainer] = useState<HTMLDivElement | null>(null);
  const attachInline = useCallback((node: HTMLDivElement | null): void => {
    inline.current = node;
    if (node !== null && element.current === null) {
      const host = document.createElement("div");
      element.current = host;
      node.appendChild(host);
      setContainer(host);
    }
  }, []);
  const attachModal = useCallback((node: HTMLDivElement | null): void => {
    if (container === null) return;
    const target = node ?? inline.current;
    target?.appendChild(container);
  }, [container]);

  return (
    <>
      <div ref={attachInline} hidden={expanded} />
      <Dialog open={expanded} onClose={onClose} title="Historical replay chart" description="Simulation only. The same chart and replay controls remain active in this view." widthClass="w-[min(96vw,1600px)]">
        <div ref={attachModal} />
      </Dialog>
      {container === null ? null : createPortal(children, container)}
    </>
  );
}
