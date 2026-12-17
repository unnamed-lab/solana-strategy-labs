import { AccessSchema, JudgeAccessResponseSchema, NonceResponseSchema, type Access } from "@/lib/contract/api";
import { StrategySessionSchema } from "@/lib/contract/saved-strategies";

/** Sign In With Solana against the injected wallet (`window.solana`). */

export interface MessageWallet {
  connect(): Promise<{ publicKey: { toString(): string } }>;
  signMessage(bytes: Uint8Array, encoding: "utf8"): Promise<{ signature: Uint8Array }>;
}

export class WalletServiceError extends Error {}

/** User-facing sign-in failure. A rejected signature is a wallet decision, not a service outage. */
export function walletFailureMessage(failure: unknown): string {
  if (failure instanceof WalletServiceError) {
    return "The account service could not confirm sign-in. Check the connection and retry shortly.";
  }
  const code = (failure as { code?: unknown } | null)?.code;
  const detail = failure instanceof Error ? failure.message : "";
  if (code === 4001 || /rejected|declined|denied/i.test(detail)) {
    return "The signature request was rejected in your wallet. Sign-in needs your approval of the login message only; no transaction is sent.";
  }
  return "Sign-in was not confirmed. Unlock your wallet and try again.";
}

export async function accountRequest(path: string, init?: RequestInit): Promise<unknown> {
  const signal = init?.signal
    ? AbortSignal.any([init.signal, AbortSignal.timeout(40000)])
    : AbortSignal.timeout(40000);
  const result = await fetch(path, { ...init, cache: "no-store", signal }).catch(() => {
    throw new WalletServiceError();
  });
  if (!result.ok) throw new WalletServiceError();
  return result.json();
}

let inFlightAccess: Promise<Access> | null = null;

/**
 * Concurrent callers (shell wallet button, Lab) share one access check.
 * The slot clears on settle, so focus, midnight and post-sign-in refreshes
 * still re-read the service; nothing is cached beyond the in-flight window.
 */
export function fetchAccess(): Promise<Access> {
  inFlightAccess ??= accountRequest("/api/auth/access")
    .then((payload) => AccessSchema.parse(payload))
    .finally(() => {
      inFlightAccess = null;
    });
  return inFlightAccess;
}

export async function submitJudgeAccess(code: string): Promise<void> {
  JudgeAccessResponseSchema.parse(await accountRequest("/api/auth/judge-access", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ code }),
  }));
}

interface PhantomNamespace {
  solana?: MessageWallet;
}

export function injectedWallet(): MessageWallet | null {
  if (typeof window === "undefined") return null;
  const providers = window as Window & { solana?: MessageWallet; phantom?: PhantomNamespace };
  // Phantom registers at window.phantom.solana and may not also claim
  // window.solana when another wallet was injected first, so prefer it.
  const wallet = providers.phantom?.solana ?? providers.solana;
  return wallet?.signMessage ? wallet : null;
}

export function solanaProviders(): MessageWallet[] {
  if (typeof window === "undefined") return [];
  const providers = window as Window & { solana?: MessageWallet; phantom?: PhantomNamespace };
  const candidates = [providers.phantom?.solana, providers.solana];
  return candidates.filter(
    (wallet, index): wallet is MessageWallet =>
      Boolean(wallet) && candidates.indexOf(wallet) === index,
  );
}

export async function signInWithWallet(wallet: MessageWallet): Promise<void> {
  const address = (await wallet.connect()).publicKey.toString();
  const post = (action: string, data: object) =>
    accountRequest(`/api/auth/${action}`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(data),
    });
  const { message } = NonceResponseSchema.parse(await post("nonce", { address }));
  if (
    !message.startsWith(`${location.host} wants you to sign in with your Solana account:\n${address}\n`) ||
    !message.includes(`\nURI: ${location.origin}\n`)
  ) {
    throw new Error("Unexpected sign-in message");
  }
  const signed = await wallet.signMessage(new TextEncoder().encode(message), "utf8");
  await post("verify", {
    address,
    message,
    signature: btoa(String.fromCharCode(...signed.signature)),
  });
}

export async function signOutWalletSession(): Promise<void> {
  const session = StrategySessionSchema.parse(await accountRequest("/api/strategies/session"));
  await accountRequest("/api/auth/session", {
    method: "DELETE",
    headers: { "x-strategy-csrf": session.csrf_token },
  });
}
