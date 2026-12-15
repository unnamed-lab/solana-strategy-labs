"use client";

import { useCallback, useEffect, useState } from "react";

import { HugeiconsIcon } from "@hugeicons/react";
import { Wallet01Icon } from "@hugeicons/core-free-icons";

import { Dialog } from "@/components/ui/overlay";
import type { Access } from "@/lib/contract/api";
import { WalletServiceError, fetchAccess, signOutWalletSession, walletFailureMessage } from "@/lib/auth/wallet";
import { SignInPanel } from "./sign-in-panel";

/**
 * Sidebar account entry. Signed-out users get the sign-in dialog (wallet in
 * normal mode, judge code only when the deployment enables it); signed-in
 * users and judges sign out from the same button. Session changes reload the
 * page so cached private pages from the previous identity are discarded.
 */
export function WalletAccess({ collapsed = false }: { collapsed?: boolean }) {
  const [access, setAccess] = useState<Access | null>(null);
  const [busy, setBusy] = useState(false);
  const [checking, setChecking] = useState(true);
  const [error, setError] = useState("");
  const [dialogOpen, setDialogOpen] = useState(false);

  const load = useCallback(() => {
    fetchAccess()
      .then((value) => {
        setAccess(value);
        setError("");
      })
      .catch(() => {
        setError("Account service unavailable. Guest research still works.");
      })
      .finally(() => setChecking(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function signOut(): Promise<void> {
    setBusy(true);
    setError("");
    try {
      await signOutWalletSession();
      window.location.reload();
    } catch (failure) {
      setError(
        failure instanceof WalletServiceError
          ? "Sign-out was not confirmed by the account service. Retry before leaving this device."
          : walletFailureMessage(failure),
      );
    } finally {
      setBusy(false);
    }
  }

  const signedIn = Boolean(access?.address);
  const judgeActive = Boolean(access?.judge_active);
  const unavailable = access === null && Boolean(error);
  const short = access?.address ? `${access.address.slice(0, 4)}…${access.address.slice(-4)}` : null;
  const label = checking
    ? "Checking…"
    : unavailable
      ? "Retry account check"
      : busy
        ? "Signing out…"
        : signedIn
          ? `Sign out (${short})`
          : judgeActive
            ? "Sign out (judge)"
            : "Sign in";

  return (
    <div className="w-full">
      <button
        type="button"
        onClick={() => {
          if (unavailable) {
            setChecking(true);
            load();
          } else if (signedIn || judgeActive) {
            void signOut();
          } else {
            setDialogOpen(true);
          }
        }}
        disabled={busy || checking || (access === null && !error)}
        aria-label={signedIn ? `Sign out of ${access?.address}` : judgeActive ? "Sign out of judge access" : unavailable ? "Retry account check" : "Sign in with Solana"}
        aria-haspopup={signedIn || judgeActive || unavailable ? undefined : "dialog"}
        className={[
          "flex min-h-11 w-full items-center rounded-input border border-line bg-surface text-sm text-muted transition-colors hover:text-ink focus-visible:outline-2 focus-visible:outline-accent disabled:opacity-60",
          collapsed ? "justify-center px-0" : "justify-between px-3",
        ].join(" ")}
      >
        <HugeiconsIcon icon={Wallet01Icon} size={16} strokeWidth={1.8} aria-hidden />
        {collapsed ? null : signedIn ? (
          <span className="tnum">{short}</span>
        ) : judgeActive ? (
          "Sign out (judge)"
        ) : (
          label
        )}
      </button>
      {!collapsed && access?.sign_in_required ? (
        <p className="mt-1.5 text-[11px] leading-4 text-muted">
          Sign-in required on this deployment. Free tier: {access.daily} backtests a day.
        </p>
      ) : null}
      {error ? (
        <p role="alert" className="mt-1.5 text-[11px] leading-4 text-neg">
          {error}
        </p>
      ) : null}
      <Dialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        title="Sign in to Strategy Lab"
        description="Research markets. Test strategies. Understand risk. Simulation only: no live orders."
      >
        <SignInPanel
          access={access}
          checking={checking}
          serviceError={error}
          onRetryAccess={() => { setChecking(true); load(); }}
        />
      </Dialog>
    </div>
  );
}
