import type { ReactElement } from "react";

import { patternName, patternState } from "@/lib/charts/synthetic-replay";
import type { FormationEvent } from "@/lib/contract/synthetic";

function utc(timestamp: number | null): string {
  return timestamp === null ? "Not confirmed" : new Date(timestamp * 1000).toISOString().replace("T", " ").slice(0, 16) + " UTC";
}

export function FormationInspector({ event, history }: { event: FormationEvent; history: readonly FormationEvent[] }): ReactElement {
  return <div className="space-y-3">
    <p className="text-sm text-ink">{patternName(event.kind)} · {patternState(event.state)}</p>
    <dl className="space-y-2 text-xs leading-5 text-muted">
      <dt>Geometric quality (not probability)</dt><dd>{event.quality} · {event.score.toFixed(1)}</dd>
      <dt>Structural confirmation</dt><dd>{utc(event.confirmed_at_ts)}</dd>
      <dt>Snapshot available at close</dt><dd>{utc(event.known_at_ts)}</dd>
      <dt>Reason</dt><dd>{event.reason}</dd>
      <dt>Frozen boundary anchors</dt><dd className="space-y-2">{event.boundaries.map((boundary, index) => <p key={`${boundary.role}:${index}`}>
        {boundary.role}: {utc(boundary.first.timestamp)} · {boundary.first.price.toFixed(4)}<br />
        {utc(boundary.second.timestamp)} · {boundary.second.price.toFixed(4)}
      </p>)}</dd>
    </dl>
    <details><summary className="min-h-11 cursor-pointer py-3 text-sm text-muted focus-visible:outline-2 focus-visible:outline-accent">Geometry and threshold evidence</summary>
      <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-words text-xs text-muted">{JSON.stringify(event.evidence, null, 2)}</pre>
    </details>
    <p className="text-xs leading-5 text-muted">{event.family === "reversals" ? "Reversal morphology only. Prior-trend and volume confirmation are not implemented." : "Geometry uses volatility-scaled engineering thresholds, not calibrated market accuracy."}</p>
    <details><summary className="min-h-11 cursor-pointer py-3 text-sm text-muted focus-visible:outline-2 focus-visible:outline-accent">Reached lifecycle snapshots ({history.length})</summary>
      <ol className="space-y-2 text-xs leading-5 text-muted">{history.map(snapshot => <li key={snapshot.id}>{utc(snapshot.known_at_ts)} · {patternState(snapshot.state)} · {snapshot.reason}</li>)}</ol>
    </details>
    <p className="break-all font-mono text-xs text-muted">{event.pattern_id}</p>
    <p className="text-xs leading-5 text-muted">Experimental rules with synthetic regression evidence. Not yet benchmarked against labelled real-market formations. The resistance benchmark below scores a different, unchanged detector.</p>
  </div>;
}
