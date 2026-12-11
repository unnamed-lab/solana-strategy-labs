"use client";

import { useState, type ReactElement } from "react";

import { Button } from "@/components/ui/primitives";
import { exportStrategy, parseStrategyJSON } from "@/lib/ai/strategy";
import type { Strategy } from "@/lib/contract/strategy";

const CONTROL = "min-h-11 w-full min-w-0 rounded-input border border-line-strong bg-surface-2 p-3 text-sm text-ink focus-visible:outline-2 focus-visible:outline-accent";

export function StrategyImport({ current, onPropose }: { current: Strategy | null; onPropose: (strategy: Strategy | null) => void }): ReactElement {
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  function review(): void {
    setError(null); setNotice(null); onPropose(null);
    try { onPropose(parseStrategyJSON(text)); setNotice("Draft validated. Review its changes below before applying."); }
    catch (failure) { setError(failure instanceof Error ? failure.message : "Check the strategy JSON."); }
  }
  function download(): void {
    if (!current) return;
    const url = URL.createObjectURL(new Blob([exportStrategy(current)], { type: "application/json" }));
    const anchor = document.createElement("a");
    anchor.href = url; anchor.download = "strategy.json"; anchor.click(); URL.revokeObjectURL(url);
    setNotice("Exported strategy rules only. Pool, costs and credentials are not part of this file.");
  }
  return <div className="min-w-0 space-y-3">
    <p className="text-sm leading-6 text-muted">Import strategy/v1 rules from another tool or LLM. Nothing is saved or run on import. The last valid editor state is preserved on errors.</p>
    <label className="block space-y-2 text-sm text-muted"><span>Strategy JSON (maximum 32 KB)</span>
      <textarea className={`${CONTROL} min-h-48 font-mono`} autoComplete="off" spellCheck={false} maxLength={32768} value={text} aria-invalid={error !== null} aria-describedby={error ? "import-error" : undefined} onChange={(event) => { setText(event.target.value); setNotice(null); onPropose(null); }} />
    </label>
    <div className="flex flex-wrap gap-2">
      <Button type="button" disabled={!text.trim()} onClick={review}>Validate and review JSON</Button>
      <Button type="button" variant="secondary" disabled={!current} onClick={download}>Export strategy JSON</Button>
      <Button type="button" variant="quiet" disabled={!current} onClick={() => { if (current) { setText(exportStrategy(current)); setError(null); } }}>Load current JSON for editing</Button>
    </div>
    {error ? <p id="import-error" role="alert" className="break-words text-sm text-neg">{error}</p> : null}
    {notice ? <p role="status" className="text-sm text-muted">{notice}</p> : null}
  </div>;
}
