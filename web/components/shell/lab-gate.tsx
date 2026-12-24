"use client";

import Link from "next/link";
import { useEffect, useState, type ReactElement, type ReactNode } from "react";

import { Pip } from "@/components/brand/pip";
import { fetchAccess, labGateState, type LabGateState } from "@/lib/auth/wallet";

/**
 * The Lab door. Pip checks that a wallet is connected and, on restricted
 * deployments, that the free basic claim (verified post plus follow) is
 * done before the workspace renders. If the account service cannot be
 * reached the door opens and the API stays the enforcer, matching the
 * guest degradation pattern elsewhere in the shell.
 */
export function LabGate({ children }: { children: ReactNode }): ReactElement {
  // Start open so server rendering and first paint show the workspace;
  // the access check below closes the door when this deployment requires it.
  const [state, setState] = useState<LabGateState>("open");
  const [handle, setHandle] = useState("unnamedcodes");

  useEffect(() => {
    let live = true;
    fetchAccess()
      .then((access) => {
        if (!live) return;
        setHandle(access.x_handle);
        setState(labGateState(access));
      })
      .catch(() => {
        if (live) setState("open");
      });
    return () => {
      live = false;
    };
  }, []);

  if (state === "open") return <>{children}</>;

  if (state === "loading") {
    return (
      <section className="flex items-center gap-4 rounded-card border border-line bg-surface p-6" aria-label="Lab access">
        <Pip pose="rest" size={72} />
        <p role="status" className="text-sm text-muted">Checking your access…</p>
      </section>
    );
  }

  const claim = state === "claim";
  return (
    <section className="flex flex-wrap items-center gap-5 rounded-card border border-line bg-surface p-6" aria-label="Lab access">
      <Pip pose="wave" size={104} bob />
      <div className="max-w-prose space-y-3">
        <h1 className="text-2xl font-medium text-ink">
          {claim ? "Almost there. Claim your free basic account." : "Hi, I am Pip. First, connect your wallet."}
        </h1>
        <p className="text-sm leading-6 text-muted">
          {claim
            ? `Paste a post by @${handle}, follow @${handle}, and the Lab opens on the basic tier with a higher daily backtest limit. Pro (from $20/month) is coming soon.`
            : `The Lab ties your strategies to your wallet. Connecting signs a login message only: no transaction and no fee. Then paste a post by @${handle} and follow @${handle} to claim free basic access.`}
        </p>
        <Link
          href="/access"
          className="inline-flex min-h-11 items-center rounded-full bg-accent px-4 text-sm font-medium text-accent-ink"
        >
          {claim ? "Claim free basic access" : "Connect wallet and claim basic access"}
        </Link>
        <p className="text-sm text-muted">Simulation only. Pip never trades and never covers a number.</p>
      </div>
    </section>
  );
}
