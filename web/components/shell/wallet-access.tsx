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
  submitJudgeAccess,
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
  const [judgeCode, setJudgeCode] = useState("");
  const [judgeBusy, setJudgeBusy] = useState(false);
  const [judgeError, setJudgeError] = useState("");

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

  async function unlockJudge(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setJudgeBusy(true);
    setJudgeError("");
    try {
      await submitJudgeAccess(judgeCode.trim());
      window.location.reload();
    } catch {
      setJudgeError("That access code was not accepted.");
    } finally {
      setJudgeBusy(false);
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
        ) : access?.judge_active ? (
          "Judge access"
        ) : (
          label
        )}
      </button>
      {!collapsed && access?.sign_in_required ? (
        <p className="mt-1.5 text-[11px] leading-4 text-muted">
          Sign-in required on this deployment. Free tier: {access.daily} backtests a day.
        </p>
      ) : null}
      {!collapsed && access?.judge_gate && !access.judge_active && !signedIn ? (
        <form onSubmit={(event) => void unlockJudge(event)} className="mt-2 space-y-1.5">
          <label className="block text-[11px] text-muted" htmlFor="judge-access-code-sidebar">Judge access code</label>
          <input
            id="judge-access-code-sidebar"
            type="password"
            name="judge-access-code"
            autoComplete="current-password"
            required
            maxLength={200}
            value={judgeCode}
            onChange={(event) => setJudgeCode(event.target.value)}
            className="min-h-11 w-full rounded-input border border-line bg-surface px-3 text-sm text-ink"
          />
          <button
            type="submit"
            disabled={judgeBusy || !judgeCode.trim()}
            className="flex min-h-11 w-full items-center justify-center rounded-input border border-line bg-surface text-sm text-muted transition-colors hover:text-ink disabled:opacity-60"
          >
            {judgeBusy ? "Checking code…" : "Unlock judge access"}
          </button>
          {judgeError ? (
            <p role="alert" className="text-[11px] leading-4 text-neg">{judgeError}</p>
          ) : null}
        </form>
      ) : null}
      {error ? (
        <p role="alert" className="mt-1.5 text-[11px] leading-4 text-neg">
          {error}
        </p>
      ) : null}
    </div>
  );
}
