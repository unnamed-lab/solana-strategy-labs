"use client";

import Link from "next/link";
import { useState, type ReactElement } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { Wallet01Icon } from "@hugeicons/core-free-icons";

import { Button } from "@/components/ui/primitives";
import type { Access } from "@/lib/contract/api";
import {
  WalletServiceError,
  injectedWallet,
  signInWithWallet,
  signOutWalletSession,
  submitJudgeAccess,
  walletFailureMessage,
} from "@/lib/auth/wallet";

interface SignInPanelProps {
  access: Access | null;
  checking: boolean;
  serviceError: string;
  onRetryAccess: () => void;
  /** Called after a successful sign-in, sign-out or judge unlock. Defaults to a reload. */
  onSessionChange?: () => void;
}

/**
 * The two access modes side by side, never merged. Normal users sign in with a
 * Solana wallet (a signed login message, verified by the backend); the judge
 * code form only appears when the deployment has the judge gate enabled.
 * Neither mode places a transaction.
 */
export function SignInPanel({ access, checking, serviceError, onRetryAccess, onSessionChange }: SignInPanelProps): ReactElement {
  const [busy, setBusy] = useState(false);
  const [walletError, setWalletError] = useState("");
  const [judgeCode, setJudgeCode] = useState("");
  const [judgeBusy, setJudgeBusy] = useState(false);
  const [judgeError, setJudgeError] = useState("");
  const reload = onSessionChange ?? ((): void => window.location.reload());

  async function connectWallet(): Promise<void> {
    setBusy(true);
    setWalletError("");
    try {
      const wallet = injectedWallet();
      if (!wallet) {
        setWalletError("no-wallet");
        return;
      }
      await signInWithWallet(wallet);
      reload();
    } catch (failure) {
      setWalletError(failure instanceof WalletServiceError ? "service" : walletFailureMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function signOut(): Promise<void> {
    setBusy(true);
    setWalletError("");
    try {
      await signOutWalletSession();
      reload();
    } catch {
      setWalletError("Sign-out was not confirmed. Retry before leaving this device.");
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
      reload();
    } catch {
      setJudgeError("That access code was not accepted. Check the code and retry.");
    } finally {
      setJudgeBusy(false);
    }
  }

  const signedIn = Boolean(access?.address);
  const short = access?.address ? `${access.address.slice(0, 4)}…${access.address.slice(-4)}` : null;

  return (
    <div className="space-y-5">
      <p className="max-w-prose text-sm leading-6 text-muted">
        Research markets, test strategies and understand risk in simulation. Backtesting never
        places live orders. Signing in proves wallet ownership with a login message only: no
        transaction, fee or trade is sent.
      </p>

      {checking && access === null ? (
        <p role="status" className="text-sm text-muted">Checking your account…</p>
      ) : access === null && serviceError ? (
        <div className="space-y-2">
          <p role="alert" className="text-sm leading-6 text-neg">{serviceError}</p>
          <Button variant="secondary" onClick={onRetryAccess}>Retry account check</Button>
        </div>
      ) : signedIn ? (
        <section aria-label="Signed in" className="space-y-3">
          <p className="text-sm leading-6 text-muted">
            <span className="text-ink">{access?.tier === "judge" ? "Judge" : "Free"} access</span>
            {short ? <> for <span className="tnum text-ink">{short}</span></> : null}.{" "}
            {access ? `${access.used} of ${access.daily} backtests used today, resetting at midnight UTC.` : null}
          </p>
          <Button variant="secondary" disabled={busy} onClick={() => void signOut()}>
            {busy ? "Signing out…" : "Sign out"}
          </Button>
        </section>
      ) : access?.judge_active ? (
        <section aria-label="Judge access active" className="space-y-3">
          <p className="text-sm leading-6 text-muted">
            <span className="text-ink">Judge access active.</span>{" "}
            {access.used} of {access.daily} backtests used today, resetting at midnight UTC.
          </p>
          <Button variant="secondary" disabled={busy} onClick={() => void signOut()}>
            {busy ? "Signing out…" : "Sign out of judge access"}
          </Button>
        </section>
      ) : (
        <section aria-label="Wallet sign-in" className="space-y-3">
          <Button className="w-full" disabled={busy} onClick={() => void connectWallet()}>
            <HugeiconsIcon icon={Wallet01Icon} size={16} strokeWidth={1.8} aria-hidden />
            {busy ? "Check your wallet…" : "Connect wallet"}
          </Button>
          {walletError === "no-wallet" ? (
            <div role="alert" className="space-y-2 text-sm leading-6 text-neg">
              <p>No compatible Solana wallet was found in this browser.</p>
              <p className="text-muted">
                Install a supported wallet such as{" "}
                <a className="text-accent underline underline-offset-4" href="https://phantom.app/">Phantom</a>{" "}
                or <a className="text-accent underline underline-offset-4" href="https://solflare.com/">Solflare</a>,
                unlock it, then retry. Strategy Lab never asks for a seed phrase or private key.
              </p>
            </div>
          ) : walletError ? (
            <p role="alert" className="text-sm leading-6 text-neg">
              {walletError === "service"
                ? "The account service could not confirm sign-in. Check the connection and retry shortly."
                : walletError}
            </p>
          ) : null}
          {access?.sign_in_required ? (
            <p className="text-xs leading-5 text-muted">
              This deployment requires wallet sign-in. Free tier: {access.daily} backtests a day.
            </p>
          ) : (
            <p className="text-xs leading-5 text-muted">
              Guests can explore cached markets; sign-in is required to save strategies and run backtests.
            </p>
          )}
        </section>
      )}

      {access?.judge_gate && !access.judge_active && !signedIn ? (
        <form onSubmit={(event) => void unlockJudge(event)} className="space-y-3 border-t border-line pt-4" aria-label="Judge access">
          <div>
            <h3 className="text-sm font-medium text-ink">Judge access</h3>
            <p className="mt-1 text-xs leading-5 text-muted">
              Judges with an access code can enter without a personal wallet. The code is checked
              by the server and never shown by this page.
            </p>
          </div>
          <label className="block space-y-1.5 text-sm text-muted" htmlFor="judge-access-code-panel">
            Judge access code
            <input
              id="judge-access-code-panel"
              type="password"
              name="judge-access-code"
              autoComplete="current-password"
              required
              maxLength={200}
              value={judgeCode}
              onChange={(event) => setJudgeCode(event.target.value)}
              className="min-h-11 w-full rounded-input border border-line bg-surface-2 px-3 text-sm text-ink focus-visible:outline-2 focus-visible:outline-accent"
            />
          </label>
          <Button type="submit" variant="secondary" className="w-full" disabled={judgeBusy || !judgeCode.trim()}>
            {judgeBusy ? "Checking code…" : "Unlock judge access"}
          </Button>
          {judgeError ? <p role="alert" className="text-sm leading-6 text-neg">{judgeError}</p> : null}
        </form>
      ) : null}

      <p className="text-xs leading-5 text-faint">
        Simulation only. See the{" "}
        <Link className="underline underline-offset-4 hover:text-muted" href="/privacy">privacy note</Link>{" "}
        and <Link className="underline underline-offset-4 hover:text-muted" href="/terms">terms</Link>.
      </p>
    </div>
  );
}
