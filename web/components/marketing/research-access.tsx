"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import type { Access } from "@/lib/contract/api";
import {
  WalletServiceError,
  fetchAccess,
  injectedWallet,
  signInWithWallet,
  signOutWalletSession,
  submitJudgeAccess,
} from "@/lib/auth/wallet";

import { TextLink } from "./primitives";

export function ResearchAccess(): React.JSX.Element {
  const [access, setAccess] = useState<Access | null>(null);
  const [busy, setBusy] = useState(false);
  const [checking, setChecking] = useState(true);
  const [error, setError] = useState("");
  const [judgeCode, setJudgeCode] = useState("");
  const [judgeBusy, setJudgeBusy] = useState(false);
  const [judgeError, setJudgeError] = useState("");
  const sequence = useRef(0);
  const load = useCallback((announceError: boolean) => {
    const current = ++sequence.current;
    fetchAccess().then(value => {
      if (current !== sequence.current) return;
      setAccess(value);
      setError("");
    }).catch(() => {
      if (current === sequence.current && announceError) {
        setError("Account sign-in is temporarily unavailable. Guest research works without an account; saved strategies and judge limits need the account service.");
      }
    }).finally(() => {
      if (current === sequence.current) setChecking(false);
    });
  }, []);
  useEffect(() => {
    const refresh = () => { if (document.visibilityState === "visible") load(false); };
    load(true);
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    const midnight = new Date();
    midnight.setUTCHours(24, 0, 0, 100);
    const rollover = window.setTimeout(() => load(false), Math.max(0, midnight.getTime() - Date.now()));
    return () => {
      sequence.current += 1;
      window.clearTimeout(rollover);
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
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
          setError("No compatible wallet found. Open this page in a Solana wallet browser, or explore as a guest.");
          return;
        }
        await signInWithWallet(wallet);
      }
      // Discard cached private pages when the browser changes identity.
      window.location.reload();
    } catch (failure) {
      if (access?.address) setError("Sign-out was not confirmed. Retry before leaving this device.");
      else if (failure instanceof WalletServiceError) setError("The account service could not confirm sign-in. Please retry shortly.");
      else setError("Sign-in was not confirmed. Unlock your wallet and try again.");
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
      setJudgeError("That access code was not accepted. Check the code and retry.");
    } finally {
      setJudgeBusy(false);
    }
  }

  return <>
    <p role="status">{access?.sign_in_required ? <>
      Sign in with Solana to continue. This deployment requires wallet sign-in;
      {` the free tier allows ${access.daily} backtests a day, resetting at midnight UTC.`}
    </> : access?.judge_active ? <>
      Judge access active.
      {` ${access.used} of ${access.daily} backtests used today. Limits reset at midnight UTC.`}
    </> : access?.address ? <>
      {access.tier === "judge" ? "Judge" : "Free"} access for {access.address.slice(0, 4)}…{access.address.slice(-4)}.
      {` ${access.used} of ${access.daily} backtests used today. Up to ${access.max_candles} candles per run. Limits reset at midnight UTC.`}
    </> : access ? "Sign in to save strategies and run backtests. Your wallet signs a login message only. No transaction or fee is involved." : error ? "You can continue as a guest while sign-in is unavailable. Saved strategies and daily judge limits return when the account service responds." : "Checking your access…"}</p>
    {access && <button type="button" className="m-button m-secondary" disabled={busy} onClick={changeSession}>
      {busy ? (access.address ? "Signing out…" : "Check your wallet…") : access.address ? "Sign out" : "Sign in with Solana"}
    </button>}
    {access?.judge_gate && !access.judge_active && !access.address ? <form onSubmit={(event) => void unlockJudge(event)} className="mt-3 flex flex-wrap items-end gap-2">
      <label className="block text-sm"><span className="mb-1 block text-xs text-muted">Judge access code</span>
        <input type="password" name="judge-access-code" autoComplete="current-password" required maxLength={200}
          value={judgeCode} onChange={(event) => setJudgeCode(event.target.value)}
          className="min-h-11 rounded-input border border-line-strong bg-surface px-3 text-sm text-ink" />
      </label>
      <button type="submit" className="m-button m-secondary min-h-11" disabled={judgeBusy || !judgeCode.trim()}>
        {judgeBusy ? "Checking code…" : "Unlock judge access"}
      </button>
      {judgeError ? <p role="alert" className="w-full text-sm text-neg">{judgeError}</p> : null}
    </form> : null}
    {!access && error && <button type="button" className="m-button m-secondary" disabled={checking} onClick={() => { setChecking(true); load(true); }}>
      {checking ? "Checking your account…" : "Retry account check"}
    </button>}
    {error && <p role="alert">{error}</p>}
    {!access && error && <p><TextLink href="/lab">Continue as guest in the Strategy Lab</TextLink></p>}
    {access?.sample && <p><TextLink href={`/runs/${access.sample}/research`}>Inspect the saved example</TextLink></p>}
  </>;
}
