"use client";

import { useId, useRef, useState } from "react";

import type { LabRunResponse } from "@/lib/api/browser";
import type { UniverseDocument } from "@/lib/contract";
import { formatNumber } from "@/lib/format";

import { Assumptions } from "./assumptions";
import { CostSensitivity } from "./cost-sensitivity";
import { FundingTable } from "./funding-table";
import { LiquidationsTable } from "./liquidations-table";
import { OutcomesHistogram } from "./outcomes-histogram";
import { RiskLog } from "./risk-events";
import { TradesTable } from "./trades-table";

type TabId = "trades" | "liquidations" | "funding" | "risk" | "costs" | "assumptions";

const TAB_ORDER: TabId[] = ["trades", "liquidations", "funding", "risk", "costs", "assumptions"];

const TAB_LABEL: Record<TabId, string> = {
  trades: "Trades",
  liquidations: "Liquidations",
  funding: "Funding",
  risk: "Risk log",
  costs: "Cost sensitivity",
  assumptions: "Assumptions",
};

export function ResultsTabs({
  data,
  universe,
}: {
  data: LabRunResponse;
  universe?: UniverseDocument;
}) {
  const [active, setActive] = useState<TabId>("trades");
  const listRef = useRef<HTMLDivElement | null>(null);
  const baseId = useId();
  const tabOrder = TAB_ORDER.filter((id) => {
    if (id === "liquidations") return data.run.manifest.risk_config.market_mode === "margin";
    if (id === "funding") return data.run.manifest.risk_config.market_mode === "margin" && (data.run.result.funding_accruals?.length ?? 0) > 0;
    return true;
  });

  const counts: Record<TabId, number | null> = {
    trades: data.run.result.trades.length,
    liquidations: data.run.result.liquidations?.length ?? data.run.result.metrics.liquidation_count ?? null,
    funding: data.run.result.funding_accruals?.length ?? null,
    risk: data.risk_events.length,
    costs: data.run.result.cost_sensitivity.runs.length,
    assumptions: null,
  };

  function move(direction: 1 | -1) {
    const index = tabOrder.indexOf(active);
    const next = tabOrder[(index + direction + tabOrder.length) % tabOrder.length];
    if (next === undefined) return;
    setActive(next);
    const buttons = listRef.current?.querySelectorAll<HTMLButtonElement>('[role="tab"]');
    buttons?.[tabOrder.indexOf(next)]?.focus();
  }

  return (
    <section aria-label="Run detail" className="rounded-card border border-line bg-surface">
      <div className="flex items-center gap-2 overflow-x-auto border-b border-line px-2 scroll-slim">
        <div
          ref={listRef}
          role="tablist"
          aria-label="Run detail"
          className="flex items-center gap-0.5 py-1.5"
          onKeyDown={(event) => {
            if (event.key === "ArrowRight") {
              event.preventDefault();
              move(1);
            } else if (event.key === "ArrowLeft") {
              event.preventDefault();
              move(-1);
            } else if (event.key === "Home") {
              event.preventDefault();
              setActive(tabOrder[0] ?? "trades");
              listRef.current?.querySelectorAll<HTMLButtonElement>('[role="tab"]')[0]?.focus();
            } else if (event.key === "End") {
              event.preventDefault();
              setActive(tabOrder[tabOrder.length - 1] ?? "trades");
              listRef.current?.querySelectorAll<HTMLButtonElement>('[role="tab"]')[tabOrder.length - 1]?.focus();
            }
          }}
        >
          {tabOrder.map((id) => {
            const selected = id === active;
            const count = counts[id];
            return (
              <button
                key={id}
                type="button"
                role="tab"
                id={`${baseId}-tab-${id}`}
                aria-selected={selected}
                aria-controls={selected ? `${baseId}-panel-${id}` : undefined}
                tabIndex={selected ? 0 : -1}
                onClick={() => setActive(id)}
                className={[
                  "inline-flex min-h-11 shrink-0 items-center gap-1.5 rounded-full px-3 text-[12px] font-medium transition-colors focus-visible:outline-2 focus-visible:outline-accent",
                  selected ? "bg-surface-3 text-ink" : "text-muted hover:bg-surface-2 hover:text-ink",
                ].join(" ")}
              >
                {TAB_LABEL[id]}
                {count === null ? null : (
                  <span className={selected ? "tnum text-[10px] text-muted" : "tnum text-[10px] text-faint"}>
                    {formatNumber(count, 0)}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      <div
        role="tabpanel"
        id={`${baseId}-panel-${active}`}
        aria-labelledby={`${baseId}-tab-${active}`}
        tabIndex={0}
        className="min-h-[220px] focus-visible:outline-offset-[-2px]"
      >
        {active === "trades" ? (
          <>
            <OutcomesHistogram trades={data.run.result.trades} />
             <TradesTable trades={data.run.result.trades} pools={universe?.pools ?? []} />
          </>
        ) : null}

        {active === "liquidations" ? (
          <LiquidationsTable
            liquidations={data.run.result.liquidations}
            liquidationCount={data.run.result.metrics.liquidation_count}
          />
        ) : null}

        {active === "funding" ? (
          <FundingTable
            accruals={data.run.result.funding_accruals}
            netFundingUsd={data.run.result.metrics.net_funding_usd}
            financingUsd={data.run.result.metrics.financing_usd}
          />
        ) : null}

        {active === "risk" ? <RiskLog events={data.risk_events} /> : null}

        {active === "costs" ? (
          <CostSensitivity
            runs={data.run.result.cost_sensitivity.runs}
            multipliers={data.run.result.cost_sensitivity.multipliers}
          />
        ) : null}

        {active === "assumptions" ? <Assumptions data={data} universe={universe} /> : null}
      </div>
    </section>
  );
}
