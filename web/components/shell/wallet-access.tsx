"use client";

import { useCallback, useEffect, useState } from "react";

import { HugeiconsIcon } from "@hugeicons/react";
import { Wallet01Icon } from "@hugeicons/core-free-icons";

import type { Access } from "@/lib/contract/api";
import {
  WalletServiceError,
  fetchAccess,
  injectedWallet,
  signInWithWallet,
  signOutWalletSession,
} from "@/lib/auth/wallet";

/**
 * Workspace sign-in. The wallet signs a login message only; no transaction
 * or fee is involved. Session changes reload the page so cached private
 * pages from the previous identity are discarded.
 */
export function WalletAccess({ collapsed = false }: { collapsed?: boolean }) {
  const [access, setAccess] = useState<Access | null>(null);
  const [busy, setBusy] = useState(false);
  const [checking, setChecking] = useState(true);
  const [error, setError] = useState("");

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

  async function changeSession(): Promise<void> {
    setBusy(true);
    setError("");
    try {
      if (access?.address) {
        await signOutWalletSession();
      } else {
        const wallet = injectedWallet();
        if (!wallet) {
          setError("No compatible wallet found. Open this page in a Solana wallet browser.");
          return;
        }
        await signInWithWallet(wallet);
      }
      window.location.reload();
    } catch (failure) {
      if (access?.address) {
        setError("Sign-out was not confirmed. Retry before leaving this device.");
      } else if (failure instanceof WalletServiceError) {
        setError("The account service could not confirm sign-in. Please retry shortly.");
      } else {
        setError("Sign-in was not confirmed. Unlock your wallet and try again.");
      }
    } finally {
      setBusy(false);
    }
  }

  const signedIn = Boolean(access?.address);
  const unavailable = access === null && Boolean(error);
  const short = access?.address ? `${access.address.slice(0, 4)}…${access.address.slice(-4)}` : null;
  const label = checking
    ? "Checking…"
    : unavailable
      ? "Retry account check"
      : busy
        ? signedIn
          ? "Signing out…"
          : "Check your wallet…"
        : signedIn
          ? `Sign out (${short})`
          : "Sign in";

  return (
    <div className="w-full">
      <button
        type="button"
        onClick={() => {
          if (unavailable) { setChecking(true); load(); }
          else void changeSession();
        }}
        disabled={busy || checking || (access === null && !error)}
        aria-label={signedIn ? `Sign out of ${access?.address}` : unavailable ? "Retry account check" : "Sign in with Solana"}
        className={[
          "flex min-h-11 w-full items-center rounded-input border border-line bg-surface text-sm text-muted transition-colors hover:text-ink disabled:opacity-60",
          collapsed ? "justify-center px-0" : "justify-between px-3",
        ].join(" ")}
      >
        <HugeiconsIcon icon={Wallet01Icon} size={16} strokeWidth={1.8} aria-hidden />
        {collapsed ? null : signedIn ? (
          <span className="tnum">{short}</span>
        ) : (
          label
        )}
      </button>
      {error ? (
        <p role="alert" className="mt-1.5 text-[11px] leading-4 text-neg">
          {error}
        </p>
      ) : null}
    </div>
  );
}
