"use client";

import { useMemo, useRef, useState } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { SlidersHorizontalIcon } from "@hugeicons/core-free-icons";

import { BrowserApiError, postRun, type LabRunResponse } from "@/lib/api/browser";
import type { FieldError, RiskPreset, UniverseDocument } from "@/lib/contract";
import { DEFAULT_TICKET, buildRequest, buildStrategy, type TicketState } from "@/lib/lab/ticket";
import { DEFAULT_TIMEFRAME, type ChartTimeframe } from "@/lib/lab/timeframes";
import { useCandleWindow, type InitialCandleWindow } from "@/lib/lab/use-candles";
import { parseStudies, serialiseStudies, type Study } from "@/lib/lab/studies";
import { CHART_STUDIES_KEY, usePreference } from "@/lib/prefs";

import { ChartWorkspace, type ChartView } from "./chart-workspace";
import { MarketBar } from "./market-bar";
import { PerformanceKpis } from "./performance-kpis";
import { Results } from "./results";
import { Ticket } from "./ticket";
import { TicketSheet } from "./ticket-sheet";
import { Button } from "@/components/ui/primitives";
import { PageHeader } from "@/components/shell/page-header";

interface LabScreenProps {
  universe: UniverseDocument;
  presets: RiskPreset[];
  mode: "fixtures" | "live";
  initialPoolId: string;
  initialWindow: InitialCandleWindow | null;
  initialRun: LabRunResponse | null;
}

type Status =
  | { kind: "idle" }
  | { kind: "running" }
  | { kind: "ready"; data: LabRunResponse }
  | { kind: "error"; message: string; fields: FieldError[] };

function prefersReducedMotion(): boolean {
  return (
    typeof window !== "undefined" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

function runPoolOf(data: LabRunResponse): string | null {
  const trade = data.run.result.trades[0];
  if (trade !== undefined) return trade.pool_id;
  const key = Object.keys(data.run.manifest.candle_hashes)[0];
  if (key === undefined) return null;
  return key.split(":")[0] ?? null;
}

export function LabScreen({
  universe,
  presets,
  mode,
  initialPoolId,
  initialWindow,
  initialRun,
}: LabScreenProps) {
  const [ticket, setTicket] = useState<TicketState>(DEFAULT_TICKET);
  const [status, setStatus] = useState<Status>(
    initialRun === null ? { kind: "idle" } : { kind: "ready", data: initialRun },
  );
  const [poolId, setPoolId] = useState(initialPoolId);
  const [view, setView] = useState<ChartView>("price");
  const [timeframe, setTimeframe] = useState<ChartTimeframe>(DEFAULT_TIMEFRAME);
  const [showEvents, setShowEvents] = useState(true);
  const [sheetOpen, setSheetOpen] = useState(false);

  const [studiesRaw, setStudiesRaw] = usePreference(CHART_STUDIES_KEY, "");
  const studies = useMemo<Study[]>(() => parseStudies(studiesRaw), [studiesRaw]);

  const { window: candleWindow, baseSeconds, loadOlder } = useCandleWindow({
    poolId,
    timeframe,
    initial: initialWindow,
  });

  const resultsRef = useRef<HTMLDivElement | null>(null);

  const counts = {
    pools: universe.pools.length,
    alive: universe.activity?.alive ?? 0,
    dead: universe.activity?.dead ?? 0,
    unknown: universe.activity?.unknown ?? 0,
  };

  function update(patch: Partial<TicketState>) {
    setTicket((current) => {
      const next = { ...current, ...patch };
      if (patch.market === "spot") {
        next.direction = "long";
        next.leverage = 1;
      }
      if (patch.market === "margin" && next.leverage < 2) {
        next.leverage = DEFAULT_TICKET.leverage;
      }
      return next;
    });
  }

  async function submit() {
    if (status.kind === "running") return;
    setStatus({ kind: "running" });
    setSheetOpen(false);

    try {
      const data = await postRun(buildRequest(ticket, presets, poolId));
      setStatus({ kind: "ready", data });
      setView("equity");

      const runPool = runPoolOf(data);
      if (runPool !== null && universe.pools.some((pool) => pool.pool_id === runPool)) {
        setPoolId(runPool);
      }

      requestAnimationFrame(() => {
        resultsRef.current?.scrollIntoView({
          behavior: prefersReducedMotion() ? "auto" : "smooth",
          block: "start",
        });
      });
    } catch (error) {
      if (error instanceof BrowserApiError) {
        setStatus({ kind: "error", message: error.message, fields: error.fieldErrors });
      } else {
        setStatus({
          kind: "error",
          message:
            "The lab could not read the answer. Nothing was stored. Try again, and check the console if it repeats.",
          fields: [],
        });
      }
    }
  }

  const running = status.kind === "running";
  const ready = status.kind === "ready" ? status.data : null;
  const selectedPool = universe.pools.find((pool) => pool.pool_id === poolId) ?? null;
  const strategy = useMemo(() => buildStrategy(ticket), [ticket]);

  const accrual = ready?.run.result.funding_accruals?.[0] ?? null;
  const funding =
    accrual === null || accrual === undefined
      ? null
      : { rate: accrual.rate, intervalHours: accrual.interval_hours };

  const ticketPanel = (
    <Ticket
      state={ticket}
      onChange={update}
      onSubmit={submit}
      running={running}
      universeLabel={
        universe.criteria.dexes.length > 0 ? "Seeded universe, all DEXes" : "Seeded universe"
      }
      universeCounts={counts}
      pool={
        selectedPool === null
          ? null
          : {
              id: selectedPool.pool_id,
              label: selectedPool.name ?? selectedPool.address.slice(0, 10),
              dex: selectedPool.dex,
            }
      }
      presets={presets}
      mode={mode}
      funding={funding}
    />
  );

  return (
    <div className="space-y-4">
      <PageHeader
        title="Strategy Lab"
        subtitle="Simulate leveraged trading strategies on Solana DEX pools"
        actions={
          <button
            type="button"
            onClick={() => setSheetOpen(true)}
            className="inline-flex h-8 items-center gap-1.5 rounded-full border border-line-strong bg-surface-2 px-3 text-[11.5px] font-medium text-ink transition-colors hover:bg-surface-3 min-[720px]:h-9 min-[720px]:px-3.5 min-[720px]:text-[12px] min-[1360px]:hidden"
          >
            <HugeiconsIcon icon={SlidersHorizontalIcon} size={15} strokeWidth={1.8} aria-hidden />
            Ticket
          </button>
        }
      />

      <div className="grid gap-4 min-[1360px]:grid-cols-[minmax(0,1fr)_clamp(350px,27%,390px)] min-[1360px]:items-start">
        <div className="min-w-0 space-y-3">
          <MarketBar
            pools={universe.pools}
            poolId={poolId}
            onPoolChange={setPoolId}
            timeframe={timeframe}
            candles={candleWindow.series}
            funding={funding}
            hasRun={ready !== null}
          />

          <ChartWorkspace
            run={ready}
            view={view}
            onViewChange={setView}
            candles={candleWindow.series}
            candleStatus={candleWindow.status}
            candleNotice={candleWindow.notice}
            timeframe={timeframe}
            onTimeframeChange={setTimeframe}
            baseSeconds={baseSeconds}
            pool={selectedPool}
            showEvents={showEvents}
            onShowEventsChange={setShowEvents}
            strategy={strategy}
            studies={studies}
            onStudiesChange={(next) => setStudiesRaw(serialiseStudies(next))}
            hasMore={candleWindow.hasMore}
            loadingOlder={candleWindow.loadingOlder}
            olderError={candleWindow.olderError}
            onLoadOlder={loadOlder}
          />

          {ready === null ? <IdleFigures /> : <PerformanceKpis run={ready} />}

          <div ref={resultsRef} className="scroll-mt-4" aria-busy={running} aria-live="polite">
            {status.kind === "idle" ? <IdleResults onOpenTicket={() => setSheetOpen(true)} /> : null}
            {status.kind === "running" ? <ResultsSkeleton /> : null}
            {status.kind === "error" ? (
              <ErrorResults message={status.message} fields={status.fields} onRetry={submit} />
            ) : null}
            {ready === null ? null : <Results data={ready} universe={universe} />}
          </div>
        </div>

        <aside className="sticky top-3 hidden max-h-[calc(100vh-1.5rem)] min-h-0 flex-col pr-0.5 min-[1360px]:flex">
          {ticketPanel}
        </aside>
      </div>

      <TicketSheet open={sheetOpen} onClose={() => setSheetOpen(false)}>
        {ticketPanel}
      </TicketSheet>
    </div>
  );
}

function IdleFigures() {
  return (
    <section className="rounded-card border border-line bg-surface px-4 py-3">
      <p className="text-[10px] leading-4 text-faint">
        Seven figures land here after a run: total return, ending equity, max drawdown, profit
        factor, expected payoff, liquidations and net funding. Funding is modelled and stays its own
        line.
      </p>
    </section>
  );
}

function IdleResults({ onOpenTicket }: { onOpenTicket: () => void }) {
  return (
    <section className="rounded-card border border-line bg-surface px-4 py-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-[13px] font-medium text-ink">No run yet</h2>
          <p className="mt-1 max-w-[76ch] text-[11px] leading-4 text-muted">
            The ticket describes one simulated account. Run it and the marked equity curve, the
            train, validation and out-of-sample split, and the cost, funding and risk detail land
            here. Until then this page shows the stored price action only.
          </p>
        </div>
        <Button variant="secondary" className="min-[1360px]:hidden" onClick={onOpenTicket}>
          Open the ticket
        </Button>
      </div>
    </section>
  );
}

function ResultsSkeleton() {
  return (
    <section className="rounded-card border border-line bg-surface" aria-hidden>
      <div className="border-b border-line px-4 py-3">
        <div className="h-3 w-44 animate-pulse rounded-full bg-surface-3" />
      </div>
      <div className="grid gap-3 p-4 sm:grid-cols-3">
        {[0, 1, 2].map((index) => (
          <div key={index} className="h-[128px] animate-pulse rounded-panel bg-surface-2" />
        ))}
      </div>
      <div className="border-t border-line px-4 py-3">
        <div className="h-3 w-64 animate-pulse rounded-full bg-surface-2" />
      </div>
    </section>
  );
}

function ErrorResults({
  message,
  fields,
  onRetry,
}: {
  message: string;
  fields: FieldError[];
  onRetry: () => void;
}) {
  return (
    <section className="rounded-card border border-line bg-surface px-4 py-5">
      <p className="text-[10px] font-medium uppercase tracking-[0.08em] text-faint">Run not started</p>
      <h2 className="mt-1.5 text-[16px] font-medium leading-6 tracking-[-0.01em] text-ink">
        The engine refused this ticket
      </h2>
      <p className="mt-1.5 max-w-prose text-[12px] leading-5 text-muted">{message}</p>
      {fields.length > 0 ? (
        <ul className="mt-3 space-y-1.5">
          {fields.map((field) => (
            <li key={`${field.path}-${field.message}`} className="text-[12px] leading-5 text-muted">
              <span className="font-mono text-[11px] text-faint">{field.path || "ticket"}</span>
              {" \u00b7 "}
              <span className="text-ink">{field.message}</span>
            </li>
          ))}
        </ul>
      ) : null}
      <Button variant="secondary" className="mt-4" onClick={onRetry}>
        Try again
      </Button>
    </section>
  );
}
