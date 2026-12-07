/**
 * The one badge that must never scroll away or disappear at a narrow width.
 * Text, not an icon: the words are the point.
 */
export function SimulationBadge() {
  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap rounded-full border border-line-strong bg-surface-2 px-3 py-1 text-[11px] font-medium text-ink">
      <span aria-hidden className="size-1.5 rounded-full bg-accent" />
      Simulation only
    </span>
  );
}
