import { clsx } from "clsx";
import type { ReactNode } from "react";
import { twMerge } from "tailwind-merge";

export function Panel({
  children,
  className,
  as: Tag = "section",
}: {
  children: ReactNode;
  className?: string;
  as?: "section" | "div" | "article" | "aside";
}) {
  return (
    <Tag className={clsx("rounded-card border border-line bg-surface", className)}>{children}</Tag>
  );
}

export function PanelHeader({
  title,
  hint,
  action,
  className,
}: {
  title: ReactNode;
  hint?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={clsx(
        "flex items-start justify-between gap-4 border-b border-line px-5 py-4",
        className,
      )}
    >
      <div className="min-w-0">
        <h2 className="text-[13px] font-medium text-ink">{title}</h2>
        {hint ? <p className="mt-1 max-w-prose text-[12px] leading-5 text-muted">{hint}</p> : null}
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </div>
  );
}

export function SectionLabel({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span className={clsx("text-[11px] font-medium text-faint", className)}>
      {children}
    </span>
  );
}

type Tone = "neutral" | "accent" | "pos" | "neg" | "warn" | "liq" | "info";

const CHIP_TONES: Record<Tone, string> = {
  neutral: "border-line-strong bg-surface-2 text-muted",
  accent: "border-accent/30 bg-accent-soft text-accent",
  pos: "border-pos/25 bg-pos/10 text-pos",
  neg: "border-neg/25 bg-neg/10 text-neg",
  warn: "border-warn/30 bg-warn/10 text-warn",
  liq: "border-liq/40 bg-liq-soft text-liq",
  info: "border-info/25 bg-info/10 text-info",
};

export function Chip({
  children,
  tone = "neutral",
  className,
}: {
  children: ReactNode;
  tone?: Tone;
  className?: string;
}) {
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-[11px] font-medium",
        CHIP_TONES[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

export function Button({
  children,
  variant = "secondary",
  className,
  type = "button",
  ...rest
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "quiet";
}) {
  const base =
    "action inline-flex min-h-11 max-w-full items-center justify-center gap-2 rounded-input px-4 py-2 text-sm font-medium transition-colors duration-100 disabled:cursor-not-allowed disabled:opacity-60";
  const variants = {
    primary: "bg-accent text-accent-ink enabled:hover:brightness-110 disabled:bg-surface-3 disabled:text-muted",
    secondary: "border border-line-strong bg-surface-2 text-ink enabled:hover:bg-surface-3",
    quiet: "text-muted hover:bg-surface-2 hover:text-ink",
  } as const;

  return (
    <button type={type} className={twMerge(base, variants[variant], className)} {...rest}>
      {children}
    </button>
  );
}

export function Stat({
  label,
  value,
  detail,
  tone = "neutral",
}: {
  label: ReactNode;
  value: ReactNode;
  detail?: ReactNode;
  tone?: Tone;
}) {
  const valueTone =
    tone === "pos"
      ? "text-pos"
      : tone === "neg"
        ? "text-neg"
        : tone === "warn"
          ? "text-warn"
          : tone === "liq"
            ? "text-liq"
            : "text-ink";

  return (
    <div className="min-w-0">
      <p className="text-[11px] text-muted">{label}</p>
      <p className={clsx("tnum mt-1 text-[22px] font-medium tracking-[-0.01em]", valueTone)}>
        {value}
      </p>
      {detail ? <p className="mt-0.5 text-[11px] leading-4 text-faint">{detail}</p> : null}
    </div>
  );
}

export function DataRow({
  label,
  value,
  tone,
  className,
}: {
  label: ReactNode;
  value: ReactNode;
  tone?: "pos" | "neg" | "warn" | "liq";
  className?: string;
}) {
  const valueTone =
    tone === "pos" ? "text-pos" : tone === "neg" ? "text-neg" : tone === "warn" ? "text-warn" : tone === "liq" ? "text-liq" : "text-ink";
  return (
    <div className={clsx("flex items-baseline justify-between gap-4 py-2", className)}>
      <dt className="text-[12px] text-muted">{label}</dt>
      <dd className={clsx("tnum text-right text-[12px]", valueTone)}>{value}</dd>
    </div>
  );
}

export function Hairline({ className }: { className?: string }) {
  return <div className={clsx("h-px w-full bg-line", className)} />;
}
