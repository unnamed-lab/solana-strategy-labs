import type { ReplayEvent, ReplayIndicatorValue } from "@/lib/contract/replay";
import { HugeiconsIcon } from "@hugeicons/react";
import { CheckmarkCircle01Icon, ChevronDownIcon, ShieldCheckIcon } from "@hugeicons/core-free-icons";
import { formatPrice, formatTimestamp, humanise } from "@/lib/format";
import {
  recordedDecisionReason,
  recordedEventTime,
  recordedRuleStatus,
  replayIndicatorLabel,
  summariseRecordedRules,
  type RecordedRuleStatus,
} from "@/lib/replay/evidence";
import { replayText } from "@/lib/replay/text";

interface DecisionPanelProps {
  event: ReplayEvent | null;
  indicators: readonly ReplayIndicatorValue[];
  /** An explicitly linked, reached signal, supplied when inspecting its fill. */
  ruleEvent?: ReplayEvent | null;
  showIndicators?: boolean;
}

const STATUS_LABELS: Readonly<Record<RecordedRuleStatus, string>> = {
  true: "True", false: "False", undefined: "Undefined", notEvaluated: "Not evaluated", unavailable: "Unavailable",
};
const DISCLOSURE = "flex min-h-11 cursor-pointer items-center text-xs font-medium text-ink focus-visible:ring-2 focus-visible:ring-accent";

export function DecisionPanel({ event, indicators, ruleEvent, showIndicators = true }: DecisionPanelProps): React.JSX.Element {
  const signal = ruleEvent ?? event;
  const rules = signal === null ? [] : summariseRecordedRules(signal);
  const time = event === null ? null : recordedEventTime(event);
  return (
    <details open className="min-w-0 overflow-hidden rounded-panel border border-line bg-surface">
      <summary className="flex min-h-10 cursor-pointer list-none items-center justify-between gap-2 border-b border-line px-3 py-2 text-[13px] font-semibold text-ink"><span className="flex items-center gap-2"><HugeiconsIcon icon={ShieldCheckIcon} size={16} className="text-accent" aria-hidden /><span id="replay-evidence-heading">Decision evidence</span></span><HugeiconsIcon icon={ChevronDownIcon} size={13} aria-hidden /></summary>
      <div className="px-3 py-2">
      {event === null ? <p className="mt-3 text-sm leading-6 text-muted">Select a reached event to inspect what the engine recorded. No explanation is inferred from the chart.</p> : (
        <div className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2"><p className="rounded-md bg-accent-soft px-2 py-1 text-xs font-medium text-accent">{event.kind === "exit" ? `Exit (${humanise(replayText(event.detail))})` : event.kind === "entry" ? "Entry filled" : humanise(replayText(event.kind))}</p><p className="tnum text-[11px] text-muted" title={`${time?.label}, sequence ${event.seq}`}>{formatTimestamp(time?.timestamp ?? event.ts).replace(/ \d{4},/, ",")}</p></div>
          {event.detail.trim() !== "" && <p className="break-words text-xs leading-5 text-ink">{humanise(replayText(event.detail, 260))}</p>}
          {typeof event.evidence.reason === "string" || event.detail.trim() === "" ? <p className="break-words text-xs leading-5 text-muted">{recordedDecisionReason(event)}</p> : null}
          {signal !== null && (
            <div className="space-y-2 text-xs">
              {signal.evidence.status !== undefined && <p className="text-ink">Recorded rule result: <RuleStatus status={recordedRuleStatus(signal.evidence.status)} /></p>}
              {rules.map((rule, index) => (
                <details key={`${rule.path}:${index}`} className="min-w-0">
                  <summary className="flex min-h-8 cursor-pointer list-none items-center justify-between gap-2 text-ink"><span className="flex min-w-0 items-center gap-2"><HugeiconsIcon icon={CheckmarkCircle01Icon} size={14} className={rule.status === "true" ? "text-accent" : "text-muted"} aria-hidden /><span className="break-words">{humanise(rule.path)}: {rule.operator}</span></span><RuleStatus status={rule.status} /></summary>
                  {rule.lag !== null && rule.lag > 0 && <p className="text-muted">Lag: {rule.lag} {rule.lag === 1 ? "bar" : "bars"}</p>}
                  {rule.reason !== null && <p className="break-words leading-5 text-muted">{rule.reason}</p>}
                  {rule.operands.length > 0 ? <dl className="space-y-3">
                    {rule.operands.map((operand, operandIndex) => (
                      <div key={`${operand.phase}:${operand.role}:${operandIndex}`} className="min-w-0">
                        <dt className="break-words leading-5 text-muted">{humanise(operand.phase)} {operand.role}: {operand.label}</dt>
                        <dd className="tnum mt-0.5 text-ink">{operand.status === "notEvaluated" ? "Not evaluated" : operand.status === "undefined" ? "Undefined" : operand.value === null ? "Value unavailable" : formatPrice(operand.value)}</dd>
                      </div>
                    ))}
                  </dl> : <p className="leading-5 text-muted">Operand evidence unavailable.</p>}
                </details>
              ))}
            </div>
          )}
          <details key={event.id} className="border-t border-line">
            <summary className={DISCLOSURE}>Recorded evidence and raw JSON</summary>
            <p className="mb-2 text-xs leading-5 text-muted">Original recorder fields for this event. Chart-only indicators are not decision inputs.</p>
            <pre className="max-h-80 overflow-auto whitespace-pre-wrap break-all text-xs leading-5 text-ink" data-testid="replay-evidence">{JSON.stringify(event.evidence, null, 2)}</pre>
          </details>
        </div>
      )}
      {showIndicators ? <details className="mt-4 border-t border-line">
        <summary className={DISCLOSURE}>Strategy indicator values at the cursor ({indicators.length})</summary>
        <p className="mb-3 text-xs leading-5 text-muted">Recorded strategy inputs at this close, not chart overlays. These are not necessarily the inputs used by the selected earlier event.</p>
        {indicators.length === 0 ? <p className="text-xs leading-5 text-muted">No recorded indicator values are available at this cursor.</p> : (
          <dl className="space-y-3">
            {indicators.map((indicator) => (
              <div key={`${indicator.pool_id}:${indicator.key}`} className="min-w-0 text-xs">
                <dt className="break-words leading-5 text-muted">{replayIndicatorLabel(indicator)}</dt>
                <dd className="tnum mt-0.5 text-ink">{indicator.value === null ? "Undefined / warm-up" : formatPrice(indicator.value)}</dd>
              </div>
            ))}
          </dl>
        )}
      </details> : null}
      </div>
    </details>
  );
}

function RuleStatus({ status }: { status: RecordedRuleStatus }): React.JSX.Element {
  return <span className={status === "true" ? "text-pos" : status === "false" ? "text-neg" : "text-muted"}>{STATUS_LABELS[status]}</span>;
}
