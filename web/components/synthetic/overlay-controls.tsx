import type { ReactElement } from "react";

import type { SyntheticRelevance, SyntheticVisibility } from "@/lib/charts/synthetic-replay";

interface OverlayControlsProps {
  visibility: SyntheticVisibility;
  relevance: SyntheticRelevance;
  families: readonly string[];
  onVisibility: (value: SyntheticVisibility) => void;
  onRelevance: (value: SyntheticRelevance) => void;
}

const SELECT = "min-h-11 w-full rounded-input border border-line-strong bg-surface-2 px-3 text-sm text-ink focus-visible:outline-2 focus-visible:outline-accent";
const TOGGLES = [
  ["supportResistance", "Support and resistance"], ["trendlines", "Trendlines"],
  ["patterns", "Chart patterns"], ["pivots", "Swing highs and lows"],
  ["events", "Breakout and breakdown markers"], ["forming", "Forming or provisional patterns"],
  ["invalidated", "Invalidated and expired patterns"], ["labels", "Pattern labels"],
  ["truth", "Ground truth (evaluation only)"],
] as const;

export function OverlayControls({ visibility, relevance, families, onVisibility, onRelevance }: OverlayControlsProps): ReactElement {
  return <details className="border-t border-line pt-2">
    <summary className="min-h-11 cursor-pointer py-3 text-sm text-ink focus-visible:outline-2 focus-visible:outline-accent">Overlay visibility and relevance</summary>
    <fieldset className="grid gap-x-5 sm:grid-cols-2">
      <legend className="sr-only">Annotation visibility</legend>
      {TOGGLES.map(([key, label]) => <label key={key} className="flex min-h-11 items-center gap-3 text-sm text-muted">
        <input name={key} className="accent-accent focus-visible:outline-2 focus-visible:outline-accent" type="checkbox" checked={visibility[key] ?? false}
          onChange={event => onVisibility({ ...visibility, [key]: event.target.checked })} />{label}
      </label>)}
    </fieldset>
    <div className="mt-3 grid gap-4 sm:grid-cols-2">
      <label className="space-y-2 text-sm text-muted">Chart pattern family<select name="pattern_family" className={SELECT} value={relevance.family} onChange={event => onRelevance({ ...relevance, family: event.target.value })}>
        <option value="all">All formations</option>{families.map(family => <option key={family} value={family}>{family.charAt(0).toUpperCase() + family.slice(1)}</option>)}
      </select></label>
      <label className="space-y-2 text-sm text-muted">Minimum geometric quality<select name="minimum_quality" className={SELECT} value={relevance.minQuality} onChange={event => onRelevance({ ...relevance, minQuality: event.target.value as SyntheticRelevance["minQuality"] })}>
        <option value="low">Low and above</option><option value="medium">Medium and above</option><option value="high">High only</option>
      </select></label>
      <label className="space-y-2 text-sm text-muted">Maximum visible formations<input name="maximum_patterns" type="number" autoComplete="off" className={SELECT} min={1} max={6} value={relevance.maxPatterns}
        onChange={event => onRelevance({ ...relevance, maxPatterns: Math.max(1, Math.min(6, Number(event.target.value) || 1)) })} /></label>
      <label className="space-y-2 text-sm text-muted">Freshness window (bars)<input name="freshness_bars" type="number" autoComplete="off" className={SELECT} min={10} max={500} value={relevance.freshnessBars}
        onChange={event => onRelevance({ ...relevance, freshnessBars: Math.max(10, Math.min(500, Number(event.target.value) || 10)) })} /></label>
    </div>
    <p className="mt-3 max-w-prose text-xs leading-5 text-muted">Display filters only. Full detector evidence, confirmation times and benchmark results stay unchanged. Quality is a deterministic geometry measure, not a probability or a trade recommendation. Select a historical event in the inspector to review its evidence.</p>
  </details>;
}
