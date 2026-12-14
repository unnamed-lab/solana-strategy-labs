"use client";

import { useEffect, useState } from "react";

import { AccessSchema, NonceResponseSchema, type Access } from "@/lib/contract/api";
import { StrategySessionSchema } from "@/lib/contract/saved-strategies";

import { TextLink } from "./primitives";

interface MessageWallet {
  connect(): Promise<{ publicKey: { toString(): string } }>;
  signMessage(bytes: Uint8Array, encoding: "utf8"): Promise<{ signature: Uint8Array }>;
}

class ServiceError extends Error {}

async function accountRequest(path: string, init?: RequestInit): Promise<unknown> {
  const signal = init?.signal
    ? AbortSignal.any([init.signal, AbortSignal.timeout(10000)])
    : AbortSignal.timeout(10000);
  const result = await fetch(path, { ...init, cache: "no-store", signal })
    .catch(() => { throw new ServiceError(); });
  if (!result.ok) throw new ServiceError();
  return result.json();
}

async function signIn(wallet: MessageWallet): Promise<void> {
  const address = (await wallet.connect()).publicKey.toString();
  const post = (action: string, data: object) => accountRequest(`/api/auth/${action}`, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(data),
  });
  const { message } = NonceResponseSchema.parse(await post("nonce", { address }));
  if (!message.startsWith(`${location.host} wants you to sign in with your Solana account:\n${address}\n`)
      || !message.includes(`\nURI: ${location.origin}\n`)) throw new Error("Unexpected sign-in message");
  const signed = await wallet.signMessage(new TextEncoder().encode(message), "utf8");
  await post("verify", { address, message, signature: btoa(String.fromCharCode(...signed.signature)) });
}

export function ResearchAccess(): React.JSX.Element {
  const [access, setAccess] = useState<Access | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    let sequence = 0;
    const load = (announceError: boolean) => {
      const current = ++sequence;
      accountRequest("/api/auth/access").then(value => {
        if (current !== sequence) return;
        setAccess(AccessSchema.parse(value));
        setError("");
      }).catch(() => {
        if (current === sequence && announceError) {
          setError("Account service unavailable. Reload this page to retry.");
        }
      });
    };
    const refresh = () => { if (document.visibilityState === "visible") load(false); };
    load(true);
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    const midnight = new Date();
    midnight.setUTCHours(24, 0, 0, 100);
    const rollover = window.setTimeout(() => load(false), Math.max(0, midnight.getTime() - Date.now()));
    return () => {
      sequence += 1;
      window.clearTimeout(rollover);
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, []);

  async function changeSession(): Promise<void> {
    setBusy(true);
    setError("");
    try {
      if (access?.address) {
        const session = StrategySessionSchema.parse(await accountRequest("/api/strategies/session"));
        await accountRequest("/api/auth/session", { method: "DELETE", headers: { "x-strategy-csrf": session.csrf_token } });
      } else {
        const wallet = (window as Window & { solana?: MessageWallet }).solana;
        if (!wallet?.signMessage) {
          setError("No compatible wallet found. Open this page in a Solana wallet browser, or explore as a guest.");
          return;
        }
        await signIn(wallet);
      }
      // Discard cached private pages when the browser changes identity.
      window.location.reload();
    } catch (failure) {
      if (access?.address) setError("Sign-out was not confirmed. Retry before leaving this device.");
      else if (failure instanceof ServiceError) setError("The account service could not confirm sign-in. Please retry shortly.");
      else setError("Sign-in was not confirmed. Unlock your wallet and try again.");
    } finally {
      setBusy(false);
    }
  }

  return <>
    <p role="status">{access?.address ? <>
      {access.tier === "judge" ? "Judge" : "Free"} access for {access.address.slice(0, 4)}…{access.address.slice(-4)}.
      {` ${access.used} of ${access.daily} backtests used today. Up to ${access.max_candles} candles per run. Limits reset at midnight UTC.`}
    </> : access ? "Sign in to save strategies and run backtests. Your wallet signs a login message only. No transaction or fee is involved." : error ? null : "Checking your access…"}</p>
    {access && <button type="button" className="m-button m-secondary" disabled={busy} onClick={changeSession}>
      {busy ? (access.address ? "Signing out…" : "Check your wallet…") : access.address ? "Sign out" : "Sign in with Solana"}
    </button>}
    {error && <p role="alert">{error}</p>}
    {access?.sample && <p><TextLink href={`/runs/${access.sample}/research`}>Inspect the saved example</TextLink></p>}
  </>;
}
