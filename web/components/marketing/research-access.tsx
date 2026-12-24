"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import type { Access } from "@/lib/contract/api";
import {
  checkBasicPost,
  claimBasicAccess,
  fetchAccess,
  injectedWallet,
  signInWithWallet,
  signOutWalletSession,
  walletFailureMessage,
} from "@/lib/auth/wallet";

import { Pip } from "@/components/brand/pip";

import { TextLink } from "./primitives";

export function ResearchAccess(): React.JSX.Element {
  const [access, setAccess] = useState<Access | null>(null);
  const [busy, setBusy] = useState(false);
  const [checking, setChecking] = useState(true);
  const [error, setError] = useState("");
  const [claimPost, setClaimPost] = useState("");
  const [claimBusy, setClaimBusy] = useState(false);
  const [claimError, setClaimError] = useState("");
  const [verifiedFor, setVerifiedFor] = useState("");
  const [followed, setFollowed] = useState(false);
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
      if (access?.address || access?.judge_active) {
        await signOutWalletSession();
      } else {
        const wallet = injectedWallet();
        if (!wallet) {
          setError("No compatible Solana wallet was found. Install a wallet such as Phantom or Solflare, unlock it, then retry. You can also explore as a guest.");
          return;
        }
        await signInWithWallet(wallet);
      }
      // Discard cached private pages when the browser changes identity.
      window.location.reload();
    } catch (failure) {
      if (access?.address || access?.judge_active) setError("Sign-out was not confirmed. Retry before leaving this device.");
      else setError(walletFailureMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  const handle = access?.x_handle ?? "unnamedcodes";

  async function verifyPost(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    const url = claimPost.trim();
    setClaimBusy(true);
    setClaimError("");
    try {
      await checkBasicPost(url);
      setVerifiedFor(url);
    } catch (failure) {
      setVerifiedFor("");
      setClaimError(failure instanceof Error && failure.message ? failure.message : `That post could not be verified as a post by @${handle}. Paste the full link of a post by @${handle} and retry.`);
    } finally {
      setClaimBusy(false);
    }
  }

  async function claimBasic(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setClaimBusy(true);
    setClaimError("");
    try {
      await claimBasicAccess(claimPost.trim(), followed);
      window.location.reload();
    } catch (failure) {
      setClaimError(failure instanceof Error && failure.message ? failure.message : "The basic claim was not accepted. Check the post link and the follow box, then retry.");
    } finally {
      setClaimBusy(false);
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
      {access.tier === "judge" ? "Judge" : access.tier === "basic" ? "Basic (free account)" : "Free"} access for {access.address.slice(0, 4)}…{access.address.slice(-4)}.
      {` ${access.used} of ${access.daily} backtests used today. Up to ${access.max_candles} candles per run. Limits reset at midnight UTC.`}
    </> : access ? "Sign in to save strategies and run backtests. Your wallet signs a login message only. No transaction or fee is involved." : error ? "You can continue as a guest while sign-in is unavailable. Saved strategies and daily judge limits return when the account service responds." : "Checking your access…"}</p>
    {access && <button type="button" className="m-button m-secondary" disabled={busy} onClick={changeSession}>
      {busy ? (access.address || access.judge_active ? "Signing out…" : "Check your wallet…") : access.address ? "Sign out" : access.judge_active ? "Sign out of judge access" : "Connect wallet"}
    </button>}
    {access?.basic_active ? <p className="mt-3 text-sm">
      You are in. Basic access is active on this wallet: follow claimed, higher daily
      backtest limit above. Pro tier (from $20/month) is coming soon and will raise limits further.
    </p> : access?.address ? <div className="mt-3">
      <div className="flex items-center gap-3">
        <Pip pose="wave" size={56} bob />
        <p className="text-sm font-medium">Step 1 of 3 · the post</p>
      </div>
      <p className="mt-1 text-sm text-muted">
        Paste the post that brought you here. Copy the link of a post by
        {` @${handle} `}on X and paste it below. Posts from other accounts will not count.
      </p>
      <form onSubmit={(event) => void verifyPost(event)} className="mt-2 flex flex-wrap items-end gap-2">
        <label className="block text-sm"><span className="mb-1 block text-xs text-muted">Post link</span>
          <input type="url" name="basic-claim-post" autoComplete="off" required maxLength={300}
            placeholder={`https://x.com/${handle}/status/…`}
            value={claimPost} onChange={(event) => setClaimPost(event.target.value)}
            className="min-h-11 w-72 rounded-input border border-line-strong bg-surface px-3 text-sm text-ink" />
        </label>
        <button type="submit" className="m-button m-secondary min-h-11" disabled={claimBusy || !claimPost.trim()}>
          {claimBusy && !verifiedFor ? "Checking post…" : "Check my post"}
        </button>
      </form>
      {verifiedFor && verifiedFor === claimPost.trim() ? <>
        <p className="mt-4 text-sm font-medium">Step 2 of 3 · the follow</p>
        <p className="mt-1 text-sm text-muted">
          Follow {`@${handle} `}on X, then come back here and tick the box.{" "}
          <TextLink href={`https://x.com/intent/follow?screen_name=${handle}`}>Follow @{handle}</TextLink>
        </p>
        <form onSubmit={(event) => void claimBasic(event)} className="mt-2 flex flex-wrap items-center gap-2">
          <label className="flex min-h-11 items-center gap-2 text-sm">
            <input type="checkbox" checked={followed} onChange={(event) => setFollowed(event.target.checked)}
              className="size-4 accent-accent" />
            I followed @{handle}
          </label>
          <button type="submit" className="m-button m-secondary min-h-11" disabled={claimBusy || !followed}>
            {claimBusy ? "Claiming…" : "Claim free basic access"}
          </button>
        </form>
      </> : null}
      {claimError ? <p role="alert" className="mt-2 text-sm text-neg">{claimError}</p> : null}
      <p className="mt-2 text-sm text-muted">
        Basic is the free account tier. Pro (from $20/month) is coming soon for higher limits.
      </p>
    </div> : null}
    {!access && error && <button type="button" className="m-button m-secondary" disabled={checking} onClick={() => { setChecking(true); load(true); }}>
      {checking ? "Checking your account…" : "Retry account check"}
    </button>}
    {error && <p role="alert">{error}</p>}
    {!access && error && <p><TextLink href="/lab">Continue as guest in the Strategy Lab</TextLink></p>}
    {access?.sample && <p><TextLink href={`/runs/${access.sample}/research`}>Inspect the saved example</TextLink></p>}
  </>;
}
