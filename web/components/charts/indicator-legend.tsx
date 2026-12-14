import type { ChartTooltipValue } from "./candle-tooltip";

export function IndicatorLegend({ label, values, study = false }: {
  label: string;
  values: readonly ChartTooltipValue[];
  study?: boolean;
}): React.JSX.Element {
  return <div className="tnum flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1 text-[11px] leading-4 text-muted" aria-label={`${label} indicator values`}>
    <span className="max-w-full truncate font-medium text-ink" title={label} style={{ color: values.length === 1 ? values[0]?.colour : undefined }}>{label}</span>
    {study ? <span className="text-muted">Study only</span> : null}
    {values.map((value) => <span key={value.id} className="inline-flex min-w-0 max-w-full items-center gap-1.5" title={value.label}>
      <span aria-hidden data-series-id={value.id} data-line-pattern={value.dashed ? "dashed" : "solid"} className="w-3 shrink-0" style={{ borderTopColor: value.colour ?? "var(--info)", borderTopWidth: value.width ?? 2, borderTopStyle: value.dashed ? "dashed" : "solid" }} />
      <span className="truncate" style={{ color: value.colour }}>{value.label === label ? null : value.label}</span>
      <span className="shrink-0 text-ink" style={{ color: value.colour }}>{value.value}</span>
    </span>)}
  </div>;
}
