"use client";

import { Suspense, use, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";

import { PageHeader } from "@/components/shell/page-header";
import { AnchorVerifyResponseSchema, type AnchorVerifyResponse } from "@/lib/contract/api";
import { SolanaClusterSchema } from "@/lib/contract/primitives";

function VerifyView({ signature }: { signature: string }) {
  const searchParams = useSearchParams();
  const clusterParam = SolanaClusterSchema.safeParse(searchParams.get("cluster") ?? "devnet");
  const cluster = clusterParam.success ? clusterParam.data : "devnet";
  const [result, setResult] = useState<AnchorVerifyResponse | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    fetch(`/api/anchor/verify/${encodeURIComponent(signature)}?cluster=${cluster}`, {
      cache: "no-store",
    })
      .then(async (response) => {
        const payload: unknown = await response.json().catch(() => null);
        if (!response.ok) throw new Error("The verify service refused that request.");
        return AnchorVerifyResponseSchema.parse(payload);
      })
      .then((parsed) => {
        if (!cancelled) setResult(parsed);
      })
      .catch(() => {
        if (!cancelled) setError("Verification is unavailable right now. Try again shortly.");
      });
    return () => {
      cancelled = true;
    };
  }, [signature, cluster]);

  return (
    <div className="space-y-4">
      <PageHeader
        title="Verify anchor"
        subtitle="Public check: the stored result is recomputed and compared with the on-chain memo."
      />
      <section className="rounded-card border border-line bg-surface p-6">
        {error ? (
          <p role="alert" className="text-sm text-neg">
            {error}
          </p>
        ) : result === null ? (
          <p role="status" className="text-sm text-muted">
            Reading the transaction and recomputing its run…
          </p>
        ) : result.match ? (
          <>
            <h2 className="text-lg font-medium text-pos">Match</h2>
            <p className="mt-2 max-w-prose text-sm leading-6 text-muted">
              This signature anchors run{" "}
              <Link
                className="text-accent hover:underline"
                href={`/runs/${encodeURIComponent(result.run_id ?? "")}/research`}
              >
                {result.run_id}
              </Link>
              . The recomputed result hash agrees with the stored hash and the memo.
            </p>
          </>
        ) : (
          <>
            <h2 className="text-lg font-medium text-neg">No match</h2>
            <p className="mt-2 max-w-prose text-sm leading-6 text-muted">
              No stored result matches this signature and memo, or the recomputation disagrees.
              Nothing has been changed by checking.
            </p>
          </>
        )}
        {result ? (
          <dl className="mt-4 space-y-1.5 text-[12px] leading-5 text-muted">
            <div className="flex flex-wrap gap-2">
              <dt className="text-faint">Signature</dt>
              <dd className="tnum break-all">{result.signature}</dd>
            </div>
            <div className="flex flex-wrap gap-2">
              <dt className="text-faint">Cluster</dt>
              <dd>{result.cluster}</dd>
            </div>
            {result.memo ? (
              <div className="flex flex-wrap gap-2">
                <dt className="text-faint">Memo</dt>
                <dd className="tnum break-all">{result.memo}</dd>
              </div>
            ) : null}
            {result.stored_hash ? (
              <div className="flex flex-wrap gap-2">
                <dt className="text-faint">Stored hash</dt>
                <dd className="tnum break-all">{result.stored_hash}</dd>
              </div>
            ) : null}
            {result.recomputed_hash ? (
              <div className="flex flex-wrap gap-2">
                <dt className="text-faint">Recomputed</dt>
                <dd className="tnum break-all">{result.recomputed_hash}</dd>
              </div>
            ) : null}
          </dl>
        ) : null}
        {result ? (
          <p className="mt-4">
            <a
              className="inline-flex min-h-11 items-center text-sm text-accent hover:underline"
              href={result.explorer_url}
              target="_blank"
              rel="noreferrer"
            >
              View on Solana Explorer
            </a>
          </p>
        ) : null}
      </section>
    </div>
  );
}

export default function VerifyPage({ params }: { params: Promise<{ signature: string }> }) {
  const { signature } = use(params);
  return (
    <Suspense
      fallback={
        <p role="status" className="text-sm text-muted">
          Loading verification…
        </p>
      }
    >
      <VerifyView signature={signature} />
    </Suspense>
  );
}
