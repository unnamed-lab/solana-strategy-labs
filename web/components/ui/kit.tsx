"use client";

import { useEffect, useId, useRef, useState } from "react";
import { HugeiconsIcon, type IconSvgElement } from "@hugeicons/react";
import { Cancel01Icon, ChevronDownIcon, MoreHorizontalIcon, Search01Icon } from "@hugeicons/core-free-icons";
import { Button } from "./primitives";

type Tone = "neutral" | "accent" | "pos" | "neg" | "warn" | "liq" | "info";

/* ------------------------------------------------------------------ panels */

export function Card({
  children,
  className,
  padded = true,
}: {
  children: React.ReactNode;
  className?: string;
  padded?: boolean;
}) {
  return (
    <section
      className={[
        "min-w-0 rounded-card border border-line bg-surface",
        padded ? "p-4" : "",
        className ?? "",
      ].join(" ")}
    >
      {children}
    </section>
  );
}

export function CardHeader({
  title,
  hint,
  action,
  className,
}: {
  title: React.ReactNode;
  hint?: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={["flex items-start justify-between gap-3", className ?? ""].join(" ")}>
      <div className="min-w-0">
        <h2 className="flex items-center gap-1.5 text-[14px] font-medium tracking-[-0.005em] text-ink">
          {title}
        </h2>
        {hint ? <p className="mt-0.5 text-[11.5px] leading-4 text-muted">{hint}</p> : null}
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </div>
  );
}

/* -------------------------------------------------------------------- tabs */

export interface TabItem<T extends string> {
  id: T;
  label: string;
  icon?: IconSvgElement;
  badge?: React.ReactNode;
}

export function Tabs<T extends string>({
  items,
  value,
  onChange,
  className,
  size = "md",
  nowrap = false,
}: {
  items: readonly TabItem<T>[];
  value: T;
  onChange: (value: T) => void;
  className?: string;
  size?: "md" | "sm";
  /** Keep every tab on one line and scroll sideways instead of wrapping. */
  nowrap?: boolean;
}) {
  return (
    <div
      role="tablist"
      aria-label="Sections"
      className={[
        nowrap
          ? "flex flex-nowrap items-center gap-1.5 overflow-x-auto scroll-slim"
          : "flex flex-wrap items-center gap-1.5",
        className ?? "",
      ].join(" ")}
    >
      {items.map((item) => {
        const active = item.id === value;
        return (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={active}
            tabIndex={active ? 0 : -1}
            onKeyDown={(event) => {
              const tabs = Array.from(event.currentTarget.parentElement!.querySelectorAll<HTMLButtonElement>('[role="tab"]'));
              const index = tabs.indexOf(event.currentTarget);
              const target = { ArrowRight: index + 1, ArrowLeft: index - 1, Home: 0, End: tabs.length - 1 }[event.key];
              if (target === undefined) return;
              event.preventDefault();
              const next = tabs[(target + tabs.length) % tabs.length];
              next?.focus();
              next?.click();
            }}
            onClick={() => onChange(item.id)}
            className={[
              nowrap ? "shrink-0 whitespace-nowrap" : "whitespace-nowrap",
              "inline-flex min-h-11 items-center gap-2 rounded-input border transition-colors",
              size === "md" ? "px-3.5 text-sm" : "px-3 text-xs",
              active
                ? "border-accent-line bg-accent-soft font-medium text-accent"
                : "border-line bg-surface text-muted hover:border-line-strong hover:text-ink",
            ].join(" ")}
          >
            {item.icon ? (
              <HugeiconsIcon
                icon={item.icon}
                size={size === "md" ? 15 : 14}
                strokeWidth={1.7}
                className={active ? "text-accent" : "text-faint"}
              />
            ) : null}
            {item.label}
            {item.badge ? <span className="text-[10.5px] text-faint">{item.badge}</span> : null}
          </button>
        );
      })}
    </div>
  );
}

/* ----------------------------------------------------------------- buttons */

export function PrimaryButton({
  children,
  className,
  type = "button",
  ...rest
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <Button type={type} variant="primary" className={className} {...rest}>{children}</Button>
  );
}

export function GhostButton({
  children,
  className,
  type = "button",
  ...rest
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <Button type={type} variant="secondary" className={className} {...rest}>{children}</Button>
  );
}

export function IconButton({
  icon,
  label,
  onClick,
  active = false,
  className,
}: {
  icon: IconSvgElement;
  label: string;
  onClick?: () => void;
  active?: boolean;
  className?: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      aria-pressed={active || undefined}
      className={[
        "grid size-11 place-items-center rounded-input border transition-colors",
        active
          ? "border-accent-line bg-accent-soft text-accent"
          : "border-line bg-surface text-faint hover:border-line-strong hover:text-ink",
        className ?? "",
      ].join(" ")}
    >
      <HugeiconsIcon icon={icon} size={16} strokeWidth={1.7} />
    </button>
  );
}

/* ------------------------------------------------------------------ status */

const PILL_TONES: Record<Tone, string> = {
  neutral: "border-line-strong bg-surface-2 text-muted",
  accent: "border-accent-line bg-accent-soft text-accent",
  pos: "border-pos/25 bg-pos/10 text-pos",
  neg: "border-neg/25 bg-neg/10 text-neg",
  warn: "border-warn/30 bg-warn/10 text-warn",
  liq: "border-liq/40 bg-liq-soft text-liq",
  info: "border-info/25 bg-info/10 text-info",
};

export function Pill({
  children,
  tone = "neutral",
  className,
}: {
  children: React.ReactNode;
  tone?: Tone;
  className?: string;
}) {
  return (
    <span
      className={[
        "inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2 py-[2px] text-[11px] font-medium leading-4",
        PILL_TONES[tone],
        className ?? "",
      ].join(" ")}
    >
      {children}
    </span>
  );
}

export function Dot({ tone = "pos" }: { tone?: "pos" | "neg" | "warn" | "accent" | "muted" }) {
  const colour =
    tone === "pos" ? "bg-pos" : tone === "neg" ? "bg-neg" : tone === "warn" ? "bg-warn" : tone === "accent" ? "bg-accent" : "bg-faint";
  return <span aria-hidden className={`h-1.5 w-1.5 rounded-full ${colour}`} />;
}

/* ------------------------------------------------------------------- stats */

export interface StatCardProps {
  icon: IconSvgElement;
  label: string;
  value: string;
  detail?: string;
  tone?: "neutral" | "pos" | "neg" | "accent" | "warn" | "info";
  spark?: React.ReactNode;
  title?: string;
}

const STAT_TONES: Record<string, string> = {
  neutral: "bg-surface-3 text-muted",
  pos: "bg-pos/12 text-pos",
  neg: "bg-neg/12 text-neg",
  accent: "bg-accent-soft text-accent",
  warn: "bg-warn/12 text-warn",
  info: "bg-info/12 text-info",
};

const VALUE_TONES: Record<string, string> = {
  neutral: "text-ink",
  pos: "text-pos",
  neg: "text-neg",
  accent: "text-ink",
  warn: "text-warn",
  info: "text-ink",
};

export function StatCard({ icon, label, value, detail, tone = "neutral", spark, title }: StatCardProps) {
  return (
    <div
      className="flex min-w-0 items-center gap-1.5 rounded-[14px] border border-line bg-surface px-2 py-2"
      title={title ?? `${label}: ${value}`}
    >
      <span
        aria-hidden
        className={`grid h-6 w-6 shrink-0 place-items-center rounded-[8px] ${STAT_TONES[tone]}`}
      >
        <HugeiconsIcon icon={icon} size={13} strokeWidth={1.8} />
      </span>
      <div className="min-w-0">
        <p className="line-clamp-2 text-[10px] leading-[1.25] text-muted">{label}</p>
        <p className={`tnum truncate text-[15px] font-semibold leading-5 tracking-[-0.01em] ${VALUE_TONES[tone]}`}>
          {value}
        </p>
        {detail ? <p className="truncate text-[10px] leading-4 text-faint">{detail}</p> : null}
      </div>
      {spark ? <div className="ml-auto shrink-0">{spark}</div> : null}
    </div>
  );
}

/* ---------------------------------------------------------------- controls */

export function Select({
  label,
  value,
  options,
  onChange,
  className,
  id,
}: {
  label?: string;
  value: string;
  options: readonly { value: string; label: string }[];
  onChange: (value: string) => void;
  className?: string;
  id?: string;
}) {
  const generated = useId();
  const selectId = id ?? generated;
  return (
    <div className={["relative", className ?? ""].join(" ")}>
      {label ? (
        <label htmlFor={selectId} className="sr-only">
          {label}
        </label>
      ) : null}
      <select
        id={selectId}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        aria-label={label}
        className="min-h-11 w-full min-w-0 appearance-none rounded-input border border-line-strong bg-surface-2 pl-3 pr-8 text-sm text-ink hover:border-muted focus:border-accent-line"
      >
        {options.map((option) => (
          <option key={option.value} value={option.value} className="bg-surface text-ink">
            {option.label}
          </option>
        ))}
      </select>
      <HugeiconsIcon
        icon={ChevronDownIcon}
        size={14}
        className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-faint"
      />
    </div>
  );
}

export function SearchField({
  value,
  onChange,
  placeholder,
  label,
  className,
}: {
  value: string;
  onChange: (value: string) => void;
  placeholder: string;
  label: string;
  className?: string;
}) {
  return (
    <div className={["relative", className ?? ""].join(" ")}>
      <HugeiconsIcon
        icon={Search01Icon}
        size={15}
        className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-faint"
      />
      <input
        type="search"
        autoComplete="off"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        aria-label={label}
        className="min-h-11 w-full min-w-0 rounded-input border border-line-strong bg-surface-2 pl-9 pr-3 text-sm text-ink placeholder:text-faint hover:border-muted focus:border-accent-line"
      />
    </div>
  );
}

export function Toggle({
  checked,
  onChange,
  label,
}: {
  checked: boolean;
  onChange: (value: boolean) => void;
  label: string;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      onClick={() => onChange(!checked)}
      className={[
        "relative h-11 w-11 shrink-0 rounded-input before:absolute before:inset-x-0 before:top-2.5 before:h-6 before:rounded-full before:border before:transition-colors",
        checked ? "before:border-accent before:bg-accent" : "before:border-muted before:bg-surface-3",
      ].join(" ")}
    >
      <span
        aria-hidden
        className={[
          "absolute top-1/2 h-[16px] w-[16px] -translate-y-1/2 rounded-full transition-[left]",
          checked ? "left-6 bg-accent-ink" : "left-1 bg-muted",
        ].join(" ")}
      />
    </button>
  );
}

export function Menu({
  items,
  label,
  align = "right",
}: {
  items: readonly {
    label: string;
    onSelect: () => void;
    icon?: IconSvgElement;
    danger?: boolean;
    disabled?: boolean;
    hint?: string;
  }[];
  label: string;
  align?: "left" | "right";
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) return;
    function onPointer(event: MouseEvent) {
      if (ref.current !== null && !ref.current.contains(event.target as Node)) setOpen(false);
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        aria-label={label}
        aria-expanded={open}
        onClick={(event) => {
          event.stopPropagation();
          setOpen((value) => !value);
        }}
        className="grid h-7 w-7 place-items-center rounded-md text-faint hover:bg-surface-3 hover:text-ink"
      >
        <HugeiconsIcon icon={MoreHorizontalIcon} size={16} />
      </button>
      {open ? (
        <div
          className={[
            "rise-in absolute top-8 z-50 w-[188px] overflow-hidden rounded-[10px] border border-line bg-surface shadow-2xl shadow-black/60",
            align === "right" ? "right-0" : "left-0",
          ].join(" ")}
        >
          {items.map((item) => (
            <button
              key={item.label}
              type="button"
              disabled={item.disabled}
              onClick={(event) => {
                event.stopPropagation();
                setOpen(false);
                item.onSelect();
              }}
              title={item.hint}
              className={[
                "flex w-full items-center gap-2 px-3 py-2 text-left text-[12px]",
                item.danger ? "text-neg" : "text-muted",
                item.disabled ? "cursor-not-allowed opacity-40" : "hover:bg-surface-2 hover:text-ink",
              ].join(" ")}
            >
              {item.icon ? <HugeiconsIcon icon={item.icon} size={14} /> : null}
              {item.label}
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}

/* ------------------------------------------------------------------ layout */

export function EmptyState({
  title,
  body,
  action,
}: {
  title: string;
  body: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="grid place-items-center rounded-[12px] border border-dashed border-line px-6 py-12 text-center">
      <p className="text-[13px] font-medium text-ink">{title}</p>
      <p className="mt-1 max-w-[42ch] text-[12px] leading-5 text-muted">{body}</p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

export function Toast({ message, onClose }: { message: string | null; onClose: () => void }) {
  useEffect(() => {
    if (message === null) return;
    const timer = setTimeout(onClose, 3200);
    return () => clearTimeout(timer);
  }, [message, onClose]);

  if (message === null) return null;

  return (
    <div
      role="status"
      className="rise-in fixed bottom-24 left-1/2 z-[60] flex -translate-x-1/2 items-center gap-2 rounded-full border border-line bg-surface-2 px-4 py-2 text-[12.5px] text-ink shadow-2xl shadow-black/50 min-[1180px]:bottom-6"
    >
      <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-accent" />
      {message}
      <button type="button" onClick={onClose} aria-label="Dismiss" className="text-faint hover:text-ink">
        <HugeiconsIcon icon={Cancel01Icon} size={13} />
      </button>
    </div>
  );
}

export function BarList({
  rows,
}: {
  rows: readonly { label: string; value: number; text: string }[];
}) {
  const peak = Math.max(0.0001, ...rows.map((row) => Math.abs(row.value)));
  return (
    <ul className="space-y-2.5">
      {rows.map((row) => {
        const width = Math.max(3, (Math.abs(row.value) / peak) * 100);
        const positive = row.value >= 0;
        return (
          <li key={row.label} className="flex items-center gap-3">
            <span className="w-[132px] shrink-0 truncate text-[12px] text-muted" title={row.label}>
              {row.label}
            </span>
            <span className="h-2 flex-1 overflow-hidden rounded-full bg-surface-3">
              <span
                className="block h-full rounded-full"
                style={{
                  width: `${width}%`,
                  background: positive
                    ? "linear-gradient(90deg,#2f9f56,#7ee55f)"
                    : "linear-gradient(90deg,#a83848,#ff6172)",
                }}
              />
            </span>
            <span
              className={`tnum w-[68px] shrink-0 text-right text-[12px] ${positive ? "text-pos" : "text-neg"}`}
            >
              {row.text}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

export function ProgressBar({ value, tone = "accent" }: { value: number; tone?: "accent" | "neg" }) {
  return (
    <span className="block h-1.5 w-full overflow-hidden rounded-full bg-surface-3">
      <span
        className="block h-full rounded-full"
        style={{
          width: `${Math.min(100, Math.max(0, value * 100))}%`,
          background:
            tone === "accent"
              ? "linear-gradient(90deg,#3fae4d,#a9ef4a)"
              : "linear-gradient(90deg,#a83848,#ff6172)",
        }}
      />
    </span>
  );
}
