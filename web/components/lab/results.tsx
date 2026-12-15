"use client";

import type { LabRunResponse } from "@/lib/api/browser";
import type { UniverseDocument } from "@/lib/contract";
import { formatNumber, shortHash } from "@/lib/format";

import { Chip } from "@/components/ui/primitives";
import { ReplayLink } from "@/components/replay/replay-link";

import { EquityPanel } from "./equity-panel";
import { ResultsTabs } from "./results-tabs";
import { ValidationPanel } from "./validation-panel";

function RunAlerts({ data }: { data: LabRunResponse }) {
  const metrics = data.run.result.metrics;
  const liquidations = metrics.liquidation_count ?? 0;
  const forced = metrics.forced_exit_count;

  if (liquidations === 0 && forced === 0 && !metrics.low_confidence) return null;

  return (
    <div className="flex flex-wrap items-center gap-2">
      {liquidations > 0 ? (
        <Chip tone="liq">
          {formatNumber(liquidations, 0)} liquidation{liquidations === 1 ? "" : "s"} at the
          maintenance threshold
        </Chip>
      ) : null}
      {forced > 0 ? (
        <Chip tone="warn">
          {formatNumber(forced, 0)} forced exit{forced === 1 ? "" : "s"} because a pool ended
        </Chip>
      ) : null}
      {metrics.low_confidence ? (
        <Chip tone="warn">Fewer than 30 trades: low confidence</Chip>
      ) : null}
    </div>
  );
}

export function Results({
  data,
  universe,
}: {
  data: LabRunResponse;
  universe?: UniverseDocument;
}) {
  const { run, notice, mode } = data;
  const { manifest, result } = run;

  return (
    <article className="min-w-0 space-y-4">
      <RunAlerts data={data} />
      <ReplayLink runId={run.run_id} />

      <div className="grid min-w-0 grid-cols-1 gap-4 min-[1280px]:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <ValidationPanel splits={result.splits} />
        <EquityPanel run={data} />
      </div>

      <ResultsTabs data={data} universe={universe} />

      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-panel border border-line bg-surface/60 px-3.5 py-2.5 text-[10px] leading-4 text-faint">
        <span className="font-mono text-muted">run {shortHash(run.run_id, 12)}</span>
        <span>
          engine <span className="font-mono text-muted">{result.engine_version}</span>
        </span>
        <span>
          result <span className="font-mono text-muted">{shortHash(result.result_hash, 12)}</span>
        </span>
        <span>
          strategy <span className="font-mono text-muted">{shortHash(manifest.strategy_hash, 12)}</span>
        </span>
        <span className="ml-auto">
          {mode === "fixtures" ? "Stored fixture simulation" : "Persisted engine simulation"}
        </span>
      </div>

      {notice === null ? null : (
        <p className="rounded-panel border border-line bg-surface-2/60 px-3.5 py-2.5 text-[11px] leading-4 text-muted">
          {notice}
        </p>
      )}
    </article>
  );
}
