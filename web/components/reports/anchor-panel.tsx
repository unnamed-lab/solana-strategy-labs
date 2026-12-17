"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import {
  AnchorConfirmResponseSchema,
  AnchorPrepareResponseSchema,
  type AnchorPrepareResponse,
} from "@/lib/contract/api";
import { SolanaClusterSchema, type SolanaCluster } from "@/lib/contract/primitives";
import { ApiErrorSchema } from "@/lib/contract/api";
import { solanaProviders } from "@/lib/auth/wallet";
import type { AnchorWallet } from "@/lib/wallet/anchor-tx";

async function postJson(path: string, body: unknown): Promise<unknown> {
  const response = await fetch(path, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
    cache: "no-store",
  });
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const parsed = ApiErrorSchema.safeParse(payload);
    throw new Error(
      parsed.success ? parsed.data.error.message : "The service refused that request.",
    );
  }
  return payload;
}

function transactionWallet(): AnchorWallet | null {
  for (const candidate of solanaProviders()) {
    const wallet = candidate as unknown as AnchorWallet;
    if (wallet.publicKey && (wallet.signAndSendTransaction || wallet.signTransaction)) {
      return wallet;
    }
  }
  return null;
}

/**
 * Anchor one result hash with a single SPL Memo transaction. The memo is
 * shown before signing, the wallet signs and sends, and the server confirms
 * by reading the transaction back before anything is recorded as anchored.
 */
export function AnchorPanel({
  runId,
  anchored,
  anchorSignature,
}: {
  runId: string;
  anchored: boolean;
  anchorSignature: string | null;
}) {
  const router = useRouter();
  const [cluster, setCluster] = useState<SolanaCluster>("devnet");
  const [prepared, setPrepared] = useState<AnchorPrepareResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [doneSignature, setDoneSignature] = useState<string | null>(null);
  const [doneCluster, setDoneCluster] = useState<SolanaCluster | null>(null);

  async function prepare(): Promise<void> {
    setBusy(true);
    setError("");
    setPrepared(null);
    try {
      const payload = await postJson("/api/anchor/prepare", { run_id: runId, cluster });
      setPrepared(AnchorPrepareResponseSchema.parse(payload));
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Prepare failed. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function signAndSend(): Promise<void> {
    if (!prepared) return;
    const wallet = transactionWallet();
    if (!wallet) {
      setError("No compatible wallet found. Open this page in a Solana wallet browser.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      // web3.js is only needed at signing time; loading it here keeps the
      // Reports page free of the transaction library until an anchor action.
      const [{ PublicKey }, { sendAnchorMemo }] = await Promise.all([
        import("@solana/web3.js"),
        import("@/lib/wallet/anchor-tx"),
      ]);
      const signature = await sendAnchorMemo({
        wallet: {
          publicKey: new PublicKey(wallet.publicKey.toString()),
          signAndSendTransaction: wallet.signAndSendTransaction
            ? (transaction) => wallet.signAndSendTransaction!(transaction)
            : undefined,
          signTransaction: wallet.signTransaction
            ? (transaction) => wallet.signTransaction!(transaction)
            : undefined,
        },
        cluster: prepared.cluster,
        memo: prepared.memo,
        memoProgramId: prepared.memo_program_id,
      });
      const confirmed = AnchorConfirmResponseSchema.parse(
        await postJson("/api/anchor/confirm", {
          run_id: runId,
          signature,
          cluster: prepared.cluster,
        }),
      );
      setDoneSignature(confirmed.signature);
      setDoneCluster(prepared.cluster);
      setPrepared(null);
      router.refresh();
    } catch (failure) {
      setError(
        failure instanceof Error ? failure.message : "Signing or confirmation failed. Try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  if (anchored || doneSignature) {
    const signature = doneSignature ?? anchorSignature;
    return (
      <div className="mt-3 rounded-[10px] border border-line bg-surface-2 px-3 py-2.5 text-[12px] leading-5">
        <p className="text-muted">
          Anchored on Solana. Anyone can recompute this result and compare it with the chain.
        </p>
        {signature ? (
          <Link
            className="mt-1 inline-flex min-h-11 items-center text-accent hover:underline"
            href={`/verify/${encodeURIComponent(signature)}${doneCluster ? `?cluster=${doneCluster}` : ""}`}
          >
            Verify this anchor
          </Link>
        ) : null}
      </div>
    );
  }

  return (
    <div className="mt-3 rounded-[10px] border border-line bg-surface-2 px-3 py-2.5 text-[12px] leading-5">
      <p className="text-muted">
        Anchor this result hash on Solana with one memo transaction from your wallet. Devnet is
        the default; mainnet spends real SOL on network fees.
      </p>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <label className="text-muted" htmlFor={`anchor-cluster-${runId}`}>
          Cluster
        </label>
        <select
          id={`anchor-cluster-${runId}`}
          value={cluster}
          disabled={busy}
          onChange={(event) => {
            const parsed = SolanaClusterSchema.safeParse(event.target.value);
            if (parsed.success) setCluster(parsed.data);
          }}
          className="min-h-11 rounded-input border border-line bg-surface px-2 text-sm text-ink"
        >
          <option value="devnet">Devnet</option>
          <option value="mainnet-beta">Mainnet</option>
        </select>
        {prepared === null ? (
          <button
            type="button"
            onClick={prepare}
            disabled={busy}
            className="inline-flex min-h-11 items-center rounded-input border border-line px-3 text-sm text-ink hover:bg-surface disabled:opacity-60"
          >
            {busy ? "Preparing…" : "Prepare anchor"}
          </button>
        ) : (
          <button
            type="button"
            onClick={signAndSend}
            disabled={busy}
            className="inline-flex min-h-11 items-center rounded-input bg-accent px-3 text-sm font-medium text-accent-ink hover:brightness-110 disabled:opacity-60"
          >
            {busy ? "Waiting for wallet…" : "Sign and send memo"}
          </button>
        )}
      </div>
      {prepared ? (
        <p className="mt-2 break-all text-[11px] text-faint">
          Memo to sign: <span className="tnum">{prepared.memo}</span>
        </p>
      ) : null}
      {error ? (
        <p role="alert" className="mt-2 text-neg">
          {error}
        </p>
      ) : null}
    </div>
  );
}
