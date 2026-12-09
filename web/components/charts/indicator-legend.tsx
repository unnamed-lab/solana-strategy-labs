import type { ChartTooltipValue } from "./candle-tooltip";

export function IndicatorLegend({ label, values, study = false }: {
  label: string;
  values: readonly ChartTooltipValue[];
  study?: boolean;
}): React.JSX.Element {
  return <div className="tnum flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1 text-[11px] leading-4 text-muted" aria-label={`${label} indicator values`}>
    <span className="max-w-full truncate font-medium text-ink" title={label}>{label}</span>
    {study ? <span className="text-muted">Study only</span> : null}
    {values.map((value) => <span key={value.id} className="inline-flex min-w-0 max-w-full items-center gap-1.5" title={value.label}>
      <span aria-hidden className="size-1.5 shrink-0 rounded-full" style={{ backgroundColor: value.colour ?? "var(--info)" }} />
      <span className="truncate">{value.label === label ? null : value.label}</span>
      <span className="shrink-0 text-ink" style={{ color: value.colour }}>{value.value}</span>
    </span>)}
  </div>;
}
