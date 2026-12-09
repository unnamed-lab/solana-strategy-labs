"use client";

import { useMemo, useState } from "react";

import { PriceChart } from "@/components/lab/price-chart";
import { buildIndicatorGroups, studyRequest } from "@/lib/indicators/build";
import { createStudy, describeStudy, type Study } from "@/lib/lab/studies";
import type { MarketCandle, MarketTimeframe } from "@/lib/markets/contracts";

const STUDIES = ["ema", "sma", "rsi", "macd"] as const;
const SECONDS: Record<MarketTimeframe, number> = { "1m": 60, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400, "1d": 86400 };

export function MarketChart({ candles, identity, label, timeframe }: {
  candles: readonly MarketCandle[];
  identity: string;
  label: string;
  timeframe: MarketTimeframe;
}): React.JSX.Element {
  const [studies, setStudies] = useState<Study[]>([]);
  const [reset, setReset] = useState(0);
  const seconds = SECONDS[timeframe];
  const groups = useMemo(() => {
    // These studies read OHLC only. The shared renderer retains null volume.
    const base = candles.map((bar) => ({ ...bar, v: bar.v ?? 0 }));
    return buildIndicatorGroups({ base, display: base, baseSeconds: seconds, displaySeconds: seconds,
      requests: [], studies: studies.map((study) => studyRequest(study.name, study.params, timeframe)) });
  }, [candles, seconds, studies, timeframe]);
  const close = candles.at(-1)?.c ?? 1;
  return <div className="min-w-0 px-3 sm:px-4" data-testid="market-price-chart">
    <div className="mb-2 flex flex-wrap items-center gap-2 border-b border-line pb-2">
      <span className="mr-auto text-xs font-medium text-accent">Candlestick · {timeframe}</span>
      <label className="flex flex-wrap items-center gap-2 text-xs text-muted">Indicators
        <select aria-label="Add market indicator" value="" className="market-control focus-visible:outline-2 focus-visible:outline-accent" disabled={studies.length >= 4}
          onChange={(event) => {
            const name = STUDIES.find((item) => item === event.target.value);
            if (name === undefined) return;
            const study = createStudy(name);
            setStudies((current) => current.some((item) => item.id === study.id) ? current : [...current, study]);
          }}>
          <option value="">Add a study…</option>{STUDIES.map((name) => <option key={name} value={name}>{name.toUpperCase()}</option>)}
        </select>
      </label>
      <button type="button" className="market-control focus-visible:outline-2 focus-visible:outline-accent" onClick={() => setReset((value) => value + 1)}>Reset view</button>
    </div>
    {studies.length === 0 ? null : <div className="mb-2 flex flex-wrap gap-2" aria-label="Market studies">
      {studies.map((study) => <button key={study.id} type="button" className="market-control focus-visible:outline-2 focus-visible:outline-accent"
        aria-label={`Remove ${describeStudy(study)}`} onClick={() => setStudies((current) => current.filter((item) => item.id !== study.id))}>
        {describeStudy(study)} · Remove
      </button>)}
      <p className="basis-full text-xs text-muted">Visual studies only. These do not change a strategy or run.</p>
    </div>}
    <PriceChart candles={candles} frameKey={`${identity}:${reset}`} bucketSeconds={seconds} label={label} timeframeLabel={timeframe}
      trades={[]} liquidations={[]} showEvents={false} groups={groups} precision={close >= 100 ? 2 : close >= 1 ? 4 : 6}
      hasMore={false} loadingOlder={false} olderError={null} onLoadOlder={() => {}} initialBars={100}
      volumeAvailable={candles.some((bar) => bar.v !== null)} heightClass="h-[380px] sm:h-[440px]" />
  </div>;
}
