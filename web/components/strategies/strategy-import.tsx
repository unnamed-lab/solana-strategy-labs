"use client";

import { useState, type ReactElement } from "react";

import { Button } from "@/components/ui/primitives";
import { exportStrategy } from "@/lib/ai/strategy";
import type { Strategy } from "@/lib/contract/strategy";
import type { IndicatorSpec } from "@/lib/contract/indicators";

const CONTROL = "min-h-11 w-full min-w-0 rounded-input border border-line-strong bg-surface-2 p-3 text-sm text-ink focus-visible:outline-2 focus-visible:outline-accent";

interface Props {
  current: Strategy | null;
  visualError?: string | null;
  catalogue: IndicatorSpec[];
  draft: string | null;
  error: string | null;
  notice: string | null;
  onDraft: (text: string) => void;
  onApply: (text: string) => void;
  onDiscard: () => void;
}

export function StrategyImport({ current, visualError, catalogue, draft, error, notice: importNotice, onDraft, onApply, onDiscard }: Props): ReactElement {
  const [notice, setNotice] = useState<string | null>(null);
  const text = draft ?? (current ? exportStrategy(current, catalogue) : "");
  function download(): void {
    if (!current) return;
    const url = URL.createObjectURL(new Blob([exportStrategy(current, catalogue)], { type: "application/json" }));
    const anchor = document.createElement("a");
    anchor.href = url; anchor.download = "strategy.json"; anchor.click(); URL.revokeObjectURL(url);
    setNotice("Exported strategy rules only. Pool, costs and credentials are not part of this file.");
  }
  return <div className="min-w-0 space-y-3">
    <p className="text-sm leading-6 text-muted">Apply strategy/v1 rules to every supported visual control. Nothing is saved or run on import. Pool, history, description, capital and execution costs are separate settings and are retained. Engine-valid expressions without visual controls are preserved in full. Unknown schema fields are refused.</p>
    <p id="import-status" role="status" className="text-sm text-muted">{draft !== null ? "Unapplied JSON draft. The visual strategy is unchanged by this text. Apply it or discard it before saving or running." : visualError ? "Visual edits need attention. Showing the last valid applied document, not the unapplied visual edits." : current ? "JSON matches the applied strategy, including all preserved expressions." : "The visual strategy needs attention. Fix the form or apply valid JSON."}</p>
    <label className="block space-y-2 text-sm text-muted"><span>Strategy JSON (maximum 32 KB)</span>
      <textarea name="strategy-json" className={`${CONTROL} min-h-48 font-mono`} autoComplete="off" spellCheck={false} value={text} aria-invalid={error !== null} aria-describedby={error ? "import-status import-error" : "import-status"} onChange={(event) => { onDraft(event.target.value); setNotice(null); }} />
    </label>
    <div className="flex flex-wrap gap-2">
      <Button type="button" onClick={() => { setNotice(null); onApply(text); }}>Apply JSON to visual builder</Button>
      <Button type="button" variant="secondary" disabled={!current} onClick={download}>Export strategy JSON</Button>
      <Button type="button" variant="quiet" disabled={draft === null} onClick={() => { if (window.confirm("Discard unapplied JSON and show the current visual strategy?")) { setNotice(null); onDiscard(); } }}>Discard JSON draft</Button>
    </div>
    {error ? <p id="import-error" role="alert" className="break-words text-sm text-neg">{error}</p> : null}
    {importNotice || notice ? <p role="status" className="text-sm text-muted">{notice ?? importNotice}</p> : null}
  </div>;
}
