"use client";

import { useState, type ReactElement } from "react";

import { Button } from "@/components/ui/primitives";
import { compareStrategies, exportStrategy } from "@/lib/ai/strategy";
import type { Strategy } from "@/lib/contract/strategy";
import type { IndicatorSpec } from "@/lib/contract/indicators";

interface Props {
  current: Strategy;
  catalogue: IndicatorSpec[];
  proposed: Strategy;
  error: string | null;
  onAccept: () => void;
  onReject: () => void;
}

export function DraftReview({ current, catalogue, proposed, error, onAccept, onReject }: Props): ReactElement {
  const [copied, setCopied] = useState(false);
  const changes = compareStrategies(current, proposed);
  async function copy(): Promise<void> {
    try { await navigator.clipboard.writeText(exportStrategy(proposed, catalogue)); setCopied(true); }
    catch { setCopied(false); }
  }
  return <section aria-label="Review strategy proposal" className="min-w-0 space-y-4 border-t border-line pt-4">
    <h3 className="font-medium text-ink">Review proposed strategy</h3>
    <p className="text-sm leading-6 text-muted">Schema-checked draft, not a backtest. Applying only changes this editor. Saving and running remain separate actions. Pool, capital and execution costs stay unchanged.</p>
    <dl className="space-y-3 text-sm">
      {changes.map((change) => <div key={change.path} className="min-w-0 space-y-1">
        <dt className="break-words font-medium text-ink">{change.path}</dt>
        <dd className="break-all text-muted">Current: {change.before}</dd>
        <dd className="break-all text-ink">Proposed: {change.after}</dd>
      </div>)}
    </dl>
    {changes.length === 0 ? <p className="text-sm text-muted">No rule changes. The proposal matches the current strategy.</p> : null}
    {error ? <p role="alert" className="text-sm text-neg">{error}</p> : null}
    <div className="flex flex-wrap gap-2">
      <Button type="button" disabled={error !== null} onClick={onAccept}>Apply to visual builder</Button>
      <Button type="button" variant="secondary" onClick={onReject}>Reject proposal</Button>
      <Button type="button" variant="quiet" onClick={() => void copy()}>{copied ? "JSON copied" : "Copy proposed JSON"}</Button>
    </div>
    <details><summary className="min-h-11 cursor-pointer text-sm text-muted">Inspect current and proposed JSON</summary>
      <div className="grid min-w-0 gap-4 lg:grid-cols-2">
        <div className="min-w-0"><h4 className="text-sm text-ink">Current strategy</h4><pre className="max-h-72 overflow-auto whitespace-pre-wrap break-all text-xs text-muted">{exportStrategy(current, catalogue)}</pre></div>
        <div className="min-w-0"><h4 className="text-sm text-ink">Proposed strategy</h4><pre className="max-h-72 overflow-auto whitespace-pre-wrap break-all text-xs text-muted">{exportStrategy(proposed, catalogue)}</pre></div>
      </div>
    </details>
  </section>;
}
