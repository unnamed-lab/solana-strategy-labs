"use client";

import { useId, useState } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { ChevronDownIcon, SquareLock02Icon } from "@hugeicons/core-free-icons";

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
  pool: { id: string; label: string; dex: string | null } | null;
  presets: readonly RiskPreset[];
  mode: "fixtures" | "live";
  funding: { rate: number; intervalHours: number } | null;
}

/*
 * The ticket is a configuration panel, not a card stack. Controls share one
 * height and one radius, sections are divided by hairlines, and the panel is
 * narrow enough that the chart keeps most of the workspace.
 */

const CONTROL = "h-8 rounded-[7px] text-[11.5px]";

function Segmented<T extends string>({
  label,
  value,
  options,
  onChange,
  disabled = false,
}: {
  label: string;
  value: T;
  options: Array<{ value: T; label: string; disabled?: boolean }>;
  onChange: (value: T) => void;
  disabled?: boolean;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className="grid h-8 auto-cols-fr grid-flow-col gap-0.5 rounded-[9px] border border-line bg-surface-2 p-0.5"
    >
      {options.map((option) => {
        const active = value === option.value;
        return (
          <button
            key={option.value}
            type="button"
            aria-pressed={active}
            disabled={disabled || option.disabled === true}
            onClick={() => onChange(option.value)}
            className={[
              "h-[26px] truncate rounded-[6px] px-2 text-[11.5px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 disabled:cursor-not-allowed",
              active
                ? "bg-accent-soft text-accent shadow-[inset_0_0_0_1px_rgba(169,239,74,0.22)]"
                : "text-muted hover:bg-surface hover:text-ink",
            ].join(" ")}
          >
            {option.label}
          </button>
        );
      })}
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
    <span className="inline-flex text-[11.5px]">
      <select
        aria-label={label}
        value={value}
        disabled={disabled}
        onChange={(event) => {
          const raw = event.target.value;
          const matched = options.find((option) => String(option.value) === raw);
          if (matched !== undefined) onChange(matched.value);
        }}
        className={[
          CONTROL,
          "cursor-pointer border border-line bg-surface-2 px-2 text-ink transition-colors hover:border-line-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 disabled:cursor-not-allowed disabled:opacity-50",
        ].join(" ")}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </span>
  );
}

function Field({
  label,
  hint,
  children,
  className
}: {
  label: string;
  hint?: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div className={className}>
      <p className="mb-1 text-[10.5px] leading-4 text-muted">{label}</p>
      {children}
      {hint ? <p className="mt-1 text-[9.5px] leading-[1.45] text-faint">{hint}</p> : null}
    </div>
  );
}

function LockedValue({ value }: { value: string }) {
  return (
    <div className="flex h-8 items-center justify-between gap-2 rounded-[7px] border border-line bg-surface-2 px-2 text-[11.5px] text-muted">
      <span className="truncate">{value}</span>
      <HugeiconsIcon
        icon={SquareLock02Icon}
        size={12}
        strokeWidth={1.8}
        aria-hidden
        className="shrink-0 text-faint"
      />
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
      <summary className="flex min-h-9 cursor-pointer list-none items-center gap-2 px-3.5 py-2 transition-colors hover:bg-surface-2/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent/50">
        <span className="tnum grid size-[18px] shrink-0 place-items-center rounded-[5px] border border-line text-[9.5px] text-faint">
          {index}
        </span>
        <span className="shrink-0 text-[11.5px] font-medium text-ink">{title}</span>
        <span className="ml-auto min-w-0 truncate text-right text-[9.5px] text-faint">{summary}</span>
        <HugeiconsIcon
          icon={ChevronDownIcon}
          size={12}
          strokeWidth={2}
          aria-hidden
          className="shrink-0 text-faint transition-transform group-open:rotate-180"
        />
      </summary>
      <div className="px-3.5 pb-3 pt-0.5">{children}</div>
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
  pool,
  presets,
  mode,
  funding,
}: TicketProps) {
  const leverageId = useId();
  const [customOpen, setCustomOpen] = useState(false);
  const isPresetLeverage = (LEVERAGE_PRESETS as readonly number[]).includes(state.leverage);
  const showCustom = customOpen || !isPresetLeverage;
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
    <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-card border border-line bg-surface">
      <div className="flex items-center justify-between gap-3 border-b border-line px-3.5 py-2.5">
        <div className="min-w-0">
          <h2 className="text-[12.5px] font-semibold leading-4 tracking-[-0.01em] text-ink">
            Strategy ticket
          </h2>
          <p className="mt-0.5 truncate text-[9.5px] leading-3.5 text-muted">
            A simulated account. No order leaves this page.
          </p>
        </div>
        <Chip tone="neutral" className="shrink-0 px-1.5 py-0 text-[10px]">
          {spot ? "Spot 1\u00d7" : `${state.leverage}\u00d7 margin`}
        </Chip>
      </div>

      <form
        className="flex min-h-0 flex-1 flex-col"
        onSubmit={(event) => {
          event.preventDefault();
          if (!running) onSubmit();
        }}
      >
        <div className="min-h-0 flex-1 divide-y divide-line overflow-y-auto scroll-slim">
          <Section index={1} title="Market" summary={pool === null ? `${universeCounts.pools} pools \u00b7 15m base` : `${pool.label} \u00b7 15m base`} defaultOpen>
            <div className="space-y-2">
              <Field
                label="Pool"
                hint="Chosen on the chart above. This run covers exactly this pool, so its trades and its price always belong together."
              >
                <div className="flex items-center justify-between gap-3 rounded-[7px] border border-line bg-surface-2 px-2.5 py-1.5">
                  <span className="truncate text-[11.5px] text-ink">
                    {pool === null ? "No pool selected" : pool.label}
                  </span>
                  <Chip tone="neutral" className="shrink-0 px-1.5 py-0 text-[10px]">
                    {pool?.dex ?? "pool"}
                  </Chip>
                </div>
              </Field>

              <Field
                label="Universe"
                hint={`${universeCounts.alive} alive, ${universeCounts.dead} dead, ${universeCounts.unknown} unknown. Dead pools stay in on purpose.`}
              >
                <div className="flex items-center justify-between gap-3 rounded-[7px] border border-line bg-surface-2 px-2.5 py-1.5">
                  <span className="truncate text-[11.5px] text-ink">{universeLabel}</span>
                  <Chip tone="neutral" className="shrink-0 px-1.5 py-0 text-[10px]">
                    {universeCounts.pools} pools
                  </Chip>
                </div>
              </Field>

              <div className="flex items-center justify-between gap-3 rounded-[7px] border border-line bg-surface-2 px-2.5 py-1.5">
                <span className="text-[11.5px] text-ink">
                  Perpetual
                  <span className="ml-1.5 text-[10px] text-faint">modelled</span>
                </span>
                <span className="truncate text-[9.5px] text-faint">marked on the pool close</span>
              </div>

              <p className="text-[9.5px] leading-[1.45] text-faint">
                The universe supplies the pool list. This screen runs one pool at a time; a portfolio
                run across the whole universe is not in this build.
              </p>
            </div>
          </Section>

          <Section
            index={2}
            title="Direction and leverage"
            summary={spot ? "Spot, long only" : `${state.leverage}\u00d7 \u00b7 ${directionLabel}`}
            defaultOpen
          >
            <div className="space-y-2.5">
              <div className="grid grid-cols-4 items-start gap-2">
                <Field className="col-span-3" label="Market model">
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

                <Field label="Leverage">
                  {spot ? (
                    <LockedValue value="1\u00d7" />
                  ) : (
                    <div className="text-[11.5px]">
                      <select
                        id={leverageId}
                        aria-label="Leverage"
                        value={showCustom ? "custom" : String(state.leverage)}
                        onChange={(event) => {
                          const raw = event.target.value;
                          if (raw === "custom") {
                            setCustomOpen(true);
                            return;
                          }
                          setCustomOpen(false);
                          onChange({ leverage: clampLeverage(Number(raw)) });
                        }}
                        className={[
                          CONTROL,
                          "w-full cursor-pointer border border-line bg-surface-2 px-2 text-ink transition-colors hover:border-line-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60",
                        ].join(" ")}
                      >
                        {LEVERAGE_PRESETS.map((value) => (
                          <option key={value} value={value}>
                            {value}&times;{value >= LEVERAGE_WARNING_ABOVE ? " high" : ""}
                          </option>
                        ))}
                        <option value="custom">Custom&hellip;</option>
                      </select>
                      {showCustom ? (
                        <input
                          aria-label="Custom leverage"
                          type="number"
                          inputMode="numeric"
                          min={1}
                          max={LEVERAGE_CEILING}
                          step={1}
                          autoFocus
                          value={state.leverage}
                          onChange={(event) => {
                            if (event.target.value === "") return;
                            setCustomOpen(true);
                            onChange({ leverage: clampLeverage(Number(event.target.value)) });
                          }}
                          className="tnum mt-1 h-8 w-full rounded-[7px] border border-line bg-surface-2 px-2 text-center text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
                        />
                      ) : null}
                    </div>
                  )}
                </Field>
              </div>

              <Field
                label="Direction"
                hint={
                  spot
                    ? undefined
                    : "Both is one ticket with two entry groups. A bar where both fire is refused, never silently preferred. Short-only is not modelled: the engine always evaluates the long entry group, so use Both for a short entry group."
                }
              >
                {spot ? (
                  <LockedValue value="Long only" />
                ) : (
                  <Segmented
                    label="Direction"
                    value={state.direction}
                    onChange={(value) => onChange({ direction: value })}
                    options={[
                      { value: "long", label: "Long" },
                      { value: "short", label: "Short", disabled: true },
                      { value: "both", label: "Both" },
                    ]}
                  />
                )}
              </Field>

              {highLeverage ? (
                <div className="rounded-[7px] border border-warn/30 bg-warn/10 px-2.5 py-1.5 text-[9.5px] leading-[1.45] text-warn">
                  {state.leverage}&times;. A single-digit adverse move can reach maintenance and close
                  the whole account. The run models that on the pool&rsquo;s own high and low, not on a
                  mark price.
                </div>
              ) : null}

              <p className="text-[9.5px] leading-[1.45] text-faint">
                {spot
                  ? "Spot is 1\u00d7 and long only. It cannot borrow, short, or be liquidated below zero cash."
                  : `Leverage runs 1\u2013${LEVERAGE_CEILING}\u00d7. Above ${LEVERAGE_WARNING_ABOVE}\u00d7, one adverse move can reach maintenance.`}
              </p>
            </div>
          </Section>

          <Section index={3} title="Entry rules" summary={rules.entry} defaultOpen>
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-1.5 text-[10.5px] text-muted">
                <span className="w-8 shrink-0 text-[9.5px] text-faint">Long</span>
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
                <div className="flex items-center gap-1.5 text-[10.5px] text-muted">
                  <span className="w-8 shrink-0 text-[9.5px] text-faint">Short</span>
                  <span>{rules.shortEntry}</span>
                </div>
              )}

              <p className="text-[9.5px] leading-[1.45] text-faint">
                Signals are read at the bar close and filled at the next open. A coarser timeframe
                reads only its last completed bar.
              </p>
            </div>
          </Section>

          <Section index={4} title="Exit rules" summary={`${rules.stop} \u00b7 ${rules.target}`}>
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-1.5 text-[10.5px] text-muted">
                <span className="w-8 shrink-0 text-[9.5px] text-faint">Exit</span>
                <span>RSI 14 above</span>
                <RuleSelect
                  label="RSI exit level"
                  value={state.exitLevel}
                  onChange={(value) => onChange({ exitLevel: value })}
                  options={[55, 60, 65, 70, 75].map((value) => ({ value, label: String(value) }))}
                />
                <span>on 15m</span>
              </div>

              <div className="flex flex-wrap items-center gap-1.5 text-[10.5px] text-muted">
                <span className="w-8 shrink-0 text-[9.5px] text-faint">Stop</span>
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

              <div className="flex flex-wrap items-center gap-1.5 text-[10.5px] text-muted">
                <span className="w-8 shrink-0 text-[9.5px] text-faint">Hold</span>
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

              <p className="text-[9.5px] leading-[1.45] text-faint">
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
            <div className="grid grid-cols-2 gap-2">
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
            <p className="mt-2 text-[9.5px] leading-[1.45] text-faint">
              Limits refuse an order; they never quietly resize it. A refusal is written to the risk
              log with the value it saw and the limit it crossed.
            </p>
          </Section>

          <Section index={6} title="Funding and costs" summary={"Funding modelled \u00b7 30 bps fee"}>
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
            <p className="mt-2 text-[9.5px] leading-[1.45] text-faint">
              Funding is a model, not an observed venue rate: no historical funding series exists for
              a DEX pool. It is kept apart from borrow interest and never presented as observed.
            </p>
          </Section>
        </div>

        <div className="shrink-0 border-t border-line bg-surface px-3.5 py-2.5">
          <Button type="submit" variant="primary" className="w-full rounded-[9px]" disabled={running}>
            {running ? "Running\u2026" : "Run backtest"}
          </Button>
          <p className="mt-1 text-center text-[9.5px] leading-[1.4] text-faint">
            {mode === "fixtures"
              ? "Fixtures mode: loads the stored run closest to this ticket, not a fresh execution."
              : "Runs on stored pool bars. No live order, ever."}
          </p>
        </div>
      </form>
    </div>
  );
}
