"use client";

import { useId } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { ChevronDownIcon } from "@hugeicons/core-free-icons";

import type { RiskPreset } from "@/lib/contract";
import { formatNumber, formatRate } from "@/lib/format";
import {
  LEVERAGE_CEILING,
  LEVERAGE_PRESETS,
  LEVERAGE_WARNING_ABOVE,
  TICKET_COSTS,
  clampLeverage,
  describeRules,
  pickPreset,
  type TicketState,
} from "@/lib/lab/ticket";

import { Button, Chip, DataRow } from "@/components/ui/primitives";

interface TicketProps {
  state: TicketState;
  onChange: (patch: Partial<TicketState>) => void;
  onSubmit: () => void;
  running: boolean;
  universeLabel: string;
  universeCounts: { pools: number; alive: number; dead: number; unknown: number };
  presets: readonly RiskPreset[];
  mode: "fixtures" | "live";
  funding: { rate: number; intervalHours: number } | null;
}

function Segmented<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: Array<{ value: T; label: string }>;
  onChange: (value: T) => void;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className="grid auto-cols-fr grid-flow-col gap-1 rounded-full border border-line bg-surface-2 p-1"
    >
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={value === option.value}
          onClick={() => onChange(option.value)}
          className={[
            "min-h-9 whitespace-nowrap rounded-full px-2 text-[12px] font-medium transition-colors",
            value === option.value
              ? "bg-surface-3 text-ink"
              : "text-muted hover:bg-surface hover:text-ink",
          ].join(" ")}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

function RuleSelect<T extends number | string>({
  label,
  value,
  options,
  onChange,
  disabled,
}: {
  label: string;
  value: T;
  options: Array<{ value: T; label: string }>;
  onChange: (value: T) => void;
  disabled?: boolean;
}) {
  return (
    <select
      aria-label={label}
      value={value}
      disabled={disabled}
      onChange={(event) => {
        const raw = event.target.value;
        const matched = options.find((option) => String(option.value) === raw);
        if (matched !== undefined) onChange(matched.value);
      }}
      className="min-h-9 cursor-pointer rounded-full border border-line bg-surface-2 px-2.5 text-[12px] text-ink transition-colors hover:border-line-strong disabled:cursor-not-allowed disabled:opacity-50"
    >
      {options.map((option) => (
        <option key={option.value} value={option.value}>
          {option.label}
        </option>
      ))}
    </select>
  );
}

function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <div>
      <p className="mb-1.5 text-[11px] text-muted">{label}</p>
      {children}
      {hint ? <p className="mt-1.5 text-[10px] leading-4 text-faint">{hint}</p> : null}
    </div>
  );
}

function Section({
  index,
  title,
  summary,
  defaultOpen = false,
  children,
}: {
  index: number;
  title: string;
  summary: string;
  defaultOpen?: boolean;
  children: React.ReactNode;
}) {
  return (
    <details open={defaultOpen} className="group">
      <summary className="flex cursor-pointer list-none items-center gap-2.5 px-4 py-2.5 transition-colors hover:bg-surface-2/60">
        <span className="tnum flex size-5 shrink-0 items-center justify-center rounded-full border border-line text-[10px] text-faint">
          {index}
        </span>
        <span className="shrink-0 text-[12px] font-medium text-ink">{title}</span>
        <span className="ml-auto min-w-0 truncate text-right text-[10px] text-faint">{summary}</span>
        <HugeiconsIcon
          icon={ChevronDownIcon}
          size={13}
          strokeWidth={2}
          aria-hidden
          className="shrink-0 text-faint transition-transform group-open:rotate-180"
        />
      </summary>
      <div className="px-4 pb-3.5 pt-0.5">{children}</div>
    </details>
  );
}

export function Ticket({
  state,
  onChange,
  onSubmit,
  running,
  universeLabel,
  universeCounts,
  presets,
  mode,
  funding,
}: TicketProps) {
  const leverageId = useId();
  const risk = pickPreset(presets, state).config;
  const rules = describeRules(state);
  const spot = state.market === "spot";
  const highLeverage = !spot && state.leverage >= LEVERAGE_WARNING_ABOVE;

  const directionLabel =
    spot || state.direction === "long"
      ? "Long only"
      : state.direction === "short"
        ? "Short only"
        : "Long and short";

  return (
    <div className="rounded-card border border-line bg-surface">
      <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3.5">
        <div className="min-w-0">
          <h2 className="text-[13px] font-medium text-ink">Strategy ticket</h2>
          <p className="mt-0.5 text-[10px] leading-4 text-muted">
            A simulated account. No order leaves this page.
          </p>
        </div>
        <Chip tone="neutral">{spot ? "Spot 1\u00d7" : `${state.leverage}\u00d7 margin`}</Chip>
      </div>

      <form
        className="flex flex-col"
        onSubmit={(event) => {
          event.preventDefault();
          if (!running) onSubmit();
        }}
      >
        <div className="divide-y divide-line">
          <Section index={1} title="Market" summary={`${universeCounts.pools} pools \u00b7 15m base`} defaultOpen>
            <div className="space-y-3">
              <Field
                label="Universe"
                hint={`${universeCounts.alive} alive, ${universeCounts.dead} dead, ${universeCounts.unknown} unknown. Dead pools stay in on purpose.`}
              >
                <div className="flex items-center justify-between gap-3 rounded-input border border-line bg-surface-2 px-3 py-2">
                  <span className="truncate text-[12px] text-ink">{universeLabel}</span>
                  <Chip tone="neutral">{universeCounts.pools} pools</Chip>
                </div>
              </Field>

              <div className="flex items-center justify-between gap-3 rounded-input border border-line bg-surface-2 px-3 py-2">
                <span className="text-[12px] text-ink">
                  Perpetual
                  <span className="ml-1.5 text-[10px] text-faint">modelled</span>
                </span>
                <span className="text-[10px] text-faint">marked on the pool close</span>
              </div>

              <p className="text-[10px] leading-4 text-faint">
                The pool is chosen on the chart above, and a stored run covers one pool today. A
                portfolio run over the whole universe is not in this build.
              </p>
            </div>
          </Section>

          <Section
            index={2}
            title="Direction and leverage"
            summary={spot ? "Spot, long only" : `${state.leverage}\u00d7 \u00b7 ${directionLabel}`}
            defaultOpen
          >
            <div className="space-y-3">
              <Field label="Market model">
                <Segmented
                  label="Market model"
                  value={state.market}
                  onChange={(value) => onChange({ market: value })}
                  options={[
                    { value: "spot", label: "Spot" },
                    { value: "margin", label: "Margin" },
                  ]}
                />
              </Field>

              {spot ? (
                <p className="rounded-input border border-line bg-surface-2 px-3 py-2 text-[10px] leading-4 text-muted">
                  1&times; by definition. Spot cannot borrow, cannot short and cannot be liquidated
                  below zero cash.
                </p>
              ) : (
                <>
                  <Field
                    label="Leverage"
                    hint="Ceiling 40×. Above ten times, one adverse move can reach maintenance."
                  >
                    <div className="flex flex-wrap items-center gap-1.5">
                      {LEVERAGE_PRESETS.map((value) => (
                        <button
                          key={value}
                          type="button"
                          aria-pressed={state.leverage === value}
                          onClick={() => onChange({ leverage: value })}
                          className={[
                            "tnum min-h-9 rounded-full border px-2.5 text-[12px] font-medium transition-colors",
                            state.leverage === value
                              ? "border-accent/40 bg-accent-soft text-accent"
                              : "border-line bg-surface-2 text-muted hover:border-line-strong hover:text-ink",
                          ].join(" ")}
                        >
                          {value}&times;
                        </button>
                      ))}
                      <label htmlFor={leverageId} className="sr-only">
                        Leverage, 1 to 40
                      </label>
                      <input
                        id={leverageId}
                        type="number"
                        inputMode="numeric"
                        min={1}
                        max={LEVERAGE_CEILING}
                        step={1}
                        value={state.leverage}
                        onChange={(event) => {
                          if (event.target.value === "") return;
                          onChange({ leverage: clampLeverage(Number(event.target.value)) });
                        }}
                        className="tnum min-h-9 w-14 rounded-full border border-line bg-surface-2 px-2 text-center text-[12px] text-ink"
                      />
                    </div>
                  </Field>

                  {highLeverage ? (
                    <div className="rounded-input border border-warn/30 bg-warn/10 px-3 py-2 text-[10px] leading-4 text-warn">
                      {state.leverage}&times;. A single-digit adverse move can reach maintenance and
                      close the whole account. The run models that on the pool&rsquo;s own high and
                      low, not on a mark price.
                    </div>
                  ) : null}

                  <Field
                    label="Direction"
                    hint="Both is one ticket with two entry groups. A bar where both fire is refused, never silently preferred."
                  >
                    <Segmented
                      label="Direction"
                      value={state.direction}
                      onChange={(value) => onChange({ direction: value })}
                      options={[
                        { value: "long", label: "Long" },
                        { value: "short", label: "Short" },
                        { value: "both", label: "Both" },
                      ]}
                    />
                  </Field>
                </>
              )}
            </div>
          </Section>

          <Section index={3} title="Entry rules" summary={rules.entry} defaultOpen>
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-muted">
                <span className="w-10 shrink-0 text-[10px] text-faint">Long</span>
                <RuleSelect
                  label="Fast EMA period"
                  value={state.fastPeriod}
                  onChange={(value) => onChange({ fastPeriod: value })}
                  options={[9, 12, 20, 21, 34].map((value) => ({ value, label: `EMA ${value}` }))}
                />
                <span>above</span>
                <RuleSelect
                  label="Slow EMA period"
                  value={state.slowPeriod}
                  onChange={(value) => onChange({ slowPeriod: value })}
                  options={[50, 100, 200].map((value) => ({ value, label: `EMA ${value}` }))}
                />
                <span>on</span>
                <RuleSelect
                  label="Trend timeframe"
                  value={state.trendTimeframe}
                  onChange={(value) => onChange({ trendTimeframe: value })}
                  options={[
                    { value: "15m" as const, label: "15m" },
                    { value: "1h" as const, label: "1h" },
                    { value: "4h" as const, label: "4h" },
                  ]}
                />
              </div>

              {rules.shortEntry === null ? null : (
                <div className="flex items-center gap-1.5 text-[11px] text-muted">
                  <span className="w-10 shrink-0 text-[10px] text-faint">Short</span>
                  <span>{rules.shortEntry}</span>
                </div>
              )}

              <p className="text-[10px] leading-4 text-faint">
                Signals are read at the bar close and filled at the next open. A coarser timeframe
                reads only its last completed bar.
              </p>
            </div>
          </Section>

          <Section index={4} title="Exit rules" summary={`${rules.stop} \u00b7 ${rules.target}`}>
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-muted">
                <span className="w-10 shrink-0 text-[10px] text-faint">Exit</span>
                <span>RSI 14 above</span>
                <RuleSelect
                  label="RSI exit level"
                  value={state.exitLevel}
                  onChange={(value) => onChange({ exitLevel: value })}
                  options={[55, 60, 65, 70, 75].map((value) => ({ value, label: String(value) }))}
                />
                <span>on 15m</span>
              </div>

              <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-muted">
                <span className="w-10 shrink-0 text-[10px] text-faint">Stop</span>
                <span>ATR 14 &times;</span>
                <RuleSelect
                  label="ATR stop multiple"
                  value={state.atrMultiple}
                  onChange={(value) => onChange({ atrMultiple: value })}
                  options={[1.5, 2, 2.5, 3, 4].map((value) => ({
                    value,
                    label: formatNumber(value, 1),
                  }))}
                />
                <span>then</span>
                <RuleSelect
                  label="Take profit in R"
                  value={state.targetR}
                  onChange={(value) => onChange({ targetR: value })}
                  options={[1, 1.5, 2, 3, 4].map((value) => ({
                    value,
                    label: `${formatNumber(value, 1)}R`,
                  }))}
                />
              </div>

              <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-muted">
                <span className="w-10 shrink-0 text-[10px] text-faint">Hold</span>
                <span>Close after</span>
                <RuleSelect
                  label="Maximum hold in bars"
                  value={state.maxHoldBars}
                  onChange={(value) => onChange({ maxHoldBars: value })}
                  options={[24, 48, 96, 192, 384].map((value) => ({
                    value,
                    label: `${value} bars`,
                  }))}
                />
              </div>

              <p className="text-[10px] leading-4 text-faint">
                A stop that gaps fills at the open. If one bar touches both stop and target, the stop
                is assumed first.
              </p>
            </div>
          </Section>

          <Section
            index={5}
            title="Risk and sizing"
            summary={`${formatNumber(state.riskPct, 2)}% risk \u00b7 ${state.maxPositions} positions`}
          >
            <div className="grid grid-cols-2 gap-3">
              <Field label="Risk per trade">
                <RuleSelect
                  label="Risk per trade"
                  value={state.riskPct}
                  onChange={(value) => onChange({ riskPct: value })}
                  options={[0.25, 0.5, 1, 2].map((value) => ({
                    value,
                    label: `${formatNumber(value, 2)}%`,
                  }))}
                />
              </Field>
              <Field label="Open positions">
                <RuleSelect
                  label="Maximum open positions"
                  value={state.maxPositions}
                  onChange={(value) => onChange({ maxPositions: value })}
                  options={[1, 2, 3, 5].map((value) => ({ value, label: String(value) }))}
                />
              </Field>
              <Field label="Daily loss limit">
                <RuleSelect
                  label="Daily loss limit"
                  value={state.dailyLossPct}
                  onChange={(value) => onChange({ dailyLossPct: value })}
                  options={[3, 5, 10, 100].map((value) => ({
                    value,
                    label: value === 100 ? "Off" : `${value}%`,
                  }))}
                />
              </Field>
              <Field label="Drawdown halt">
                <RuleSelect
                  label="Maximum drawdown"
                  value={state.maxDrawdownPct}
                  onChange={(value) => onChange({ maxDrawdownPct: value })}
                  options={[10, 20, 30, 100].map((value) => ({
                    value,
                    label: value === 100 ? "Off" : `${value}%`,
                  }))}
                />
              </Field>
            </div>
            <p className="mt-2.5 text-[10px] leading-4 text-faint">
              Limits refuse an order; they never quietly resize it. A refusal is written to the risk
              log with the value it saw and the limit it crossed.
            </p>
          </Section>

          <Section index={6} title="Funding and costs" summary="Funding modelled \u00b7 30 bps fee">
            <dl className="divide-y divide-line/60">
              <DataRow label="Funding model" value="Fixed rate, modelled" />
              <DataRow
                label="Rate, 8h"
                value={funding === null ? "returned with the run" : formatRate(funding.rate)}
              />
              <DataRow
                label="Accrual interval"
                value={funding === null ? "8h" : `${formatNumber(funding.intervalHours, 0)}h`}
              />
              <DataRow
                label="Borrow"
                value={`${formatNumber(risk.borrow_rate_bps_per_day, 1)} bps per day`}
              />
              <DataRow
                label="Maintenance"
                value={`${formatNumber(risk.maintenance_margin_pct, 1)}% of gross`}
              />
              <DataRow
                label="Liquidation fee"
                value={`${formatNumber(risk.liquidation_fee_bps, 0)} bps`}
              />
              <DataRow label="Fee, each side" value={`${TICKET_COSTS.fee_bps} bps`} />
              <DataRow
                label="Slippage"
                value={`${TICKET_COSTS.base_slippage_bps} bps + ${TICKET_COSTS.impact_bps} bps impact`}
              />
              <DataRow
                label="Order cap"
                value={`${formatNumber(TICKET_COSTS.max_participation * 100, 0)}% of the bar`}
              />
              <DataRow label="If a pool dies" value="Forced close, no haircut" />
            </dl>
            <p className="mt-2.5 text-[10px] leading-4 text-faint">
              Funding is a model, not an observed venue rate: no historical funding series exists for
              a DEX pool. It is kept apart from borrow interest and never presented as observed.
            </p>
          </Section>
        </div>

        <div className="sticky bottom-0 z-10 border-t border-line bg-surface px-4 py-3">
          <Button type="submit" variant="primary" className="w-full" disabled={running}>
            {running ? "Running\u2026" : "Run backtest"}
          </Button>
          <p className="mt-1.5 text-center text-[10px] leading-4 text-faint">
            {mode === "fixtures"
              ? "Fixtures mode: loads the stored run closest to this ticket, not a fresh execution."
              : "Runs on stored pool bars. No live order, ever."}
          </p>
        </div>
      </form>
    </div>
  );
}
