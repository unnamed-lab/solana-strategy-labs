"use client";

import { useMemo, useRef, useState } from "react";
import { HugeiconsIcon, type IconSvgElement } from "@hugeicons/react";
import {
  Activity01Icon,
  Alert02Icon,
  Calendar03Icon,
  ChartCandlestickIcon,
  ChartColumnIcon,
  CheckmarkCircle02Icon,
  Clock01Icon,
  Coins01Icon,
  Copy01Icon,
  CreditCardIcon,
  Database01Icon,
  Delete02Icon,
  Download01Icon,
  FlashIcon,
  GlobeIcon,
  InformationCircleIcon,
  Key01Icon,
  Link01Icon,
  LockIcon,
  Moon02Icon,
  Notification03Icon,
  PencilEdit01Icon,
  PlugSocketIcon,
  Rocket01Icon,
  ServerStack01Icon,
  Shield01Icon,
  SlidersHorizontalIcon,
  Upload01Icon,
  UserCircleIcon,
  UserGroupIcon,
  Wallet01Icon,
} from "@hugeicons/core-free-icons";

import { PageHeader } from "@/components/shell/page-header";
import { Card, EmptyState, GhostButton, Pill, ProgressBar, Toast, Toggle } from "@/components/ui/kit";
import type { RiskPreset } from "@/lib/contract";
import { formatDate, formatNumber } from "@/lib/format";
import {
  PAGE_SIZE_KEY,
  REDUCE_MOTION_KEY,
  WORKSPACE_NAME_KEY,
  applyMotionPreference,
  clearPreferences,
  exportPreferences,
  readPreference,
  usePreference,
  usePreferenceRevision,
  writePreference,
} from "@/lib/prefs";

/*
 * Settings. Every control on this screen changes something a screen actually
 * reads: the motion class on the document, the table page size, the workspace
 * name, or the local settings file. Anything this build cannot do (an account,
 * a plan, a notification channel) says so in a sentence rather than offering a
 * switch that goes nowhere.
 */

type TabId =
  | "account"
  | "risk"
  | "workspace"
  | "notifications"
  | "integrations"
  | "billing"
  | "team";

interface TabDef {
  id: TabId;
  label: string;
  icon: IconSvgElement;
}

const TABS: readonly TabDef[] = [
  { id: "account", label: "Account", icon: UserCircleIcon },
  { id: "risk", label: "Trading & risk", icon: SlidersHorizontalIcon },
  { id: "workspace", label: "Chart & workspace", icon: ChartColumnIcon },
  { id: "notifications", label: "Notifications", icon: Notification03Icon },
  { id: "integrations", label: "Integrations", icon: PlugSocketIcon },
  { id: "billing", label: "Billing & plan", icon: CreditCardIcon },
  { id: "team", label: "Team", icon: UserGroupIcon },
];

export interface SettingsCounts {
  runs: number;
  strategies: number;
  pools: number;
  alive: number;
  dead: number;
  series: number;
  bars: number;
  anchored: number;
  succeeded: number;
  riskEvents: number;
  trades: number;
}

export interface SettingsScreenProps {
  mode: "fixtures" | "live";
  counts: SettingsCounts;
  engineVersion: string | null;
  timeframe: string | null;
  firstRunAt: number | null;
  presets: readonly RiskPreset[];
  env: {
    coingecko: boolean;
    rpc: boolean;
    network: string | null;
    siws: boolean;
  };
}

/* --------------------------------------------------------------- primitives */

function SectionHeader({
  icon,
  title,
  hint,
  action,
}: {
  icon: IconSvgElement;
  title: string;
  hint?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex items-start justify-between gap-3">
      <div className="flex min-w-0 items-start gap-3">
        <span
          aria-hidden
          className="grid h-10 w-10 shrink-0 place-items-center rounded-[11px] border border-accent-line bg-[linear-gradient(180deg,rgba(169,239,74,0.18),rgba(169,239,74,0.04))] text-accent"
        >
          <HugeiconsIcon icon={icon} size={19} strokeWidth={1.7} />
        </span>
        <div className="min-w-0">
          <h2 className="text-[15px] font-semibold leading-5 tracking-[-0.01em] text-ink">{title}</h2>
          {hint ? <p className="mt-0.5 text-[11.5px] leading-4 text-muted">{hint}</p> : null}
        </div>
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </div>
  );
}

function SettingRow({
  icon,
  label,
  hint,
  control,
}: {
  icon: IconSvgElement;
  label: string;
  hint?: string;
  control: React.ReactNode;
}) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-line py-3 last:border-b-0">
      <div className="flex min-w-0 items-start gap-2.5">
        <HugeiconsIcon icon={icon} size={15} strokeWidth={1.7} className="mt-0.5 shrink-0 text-faint" />
        <div className="min-w-0">
          <p className="text-[12.5px] leading-4 text-ink">{label}</p>
          {hint ? <p className="mt-0.5 text-[11px] leading-4 text-faint">{hint}</p> : null}
        </div>
      </div>
      <div className="shrink-0">{control}</div>
    </div>
  );
}

function ValueChip({ children }: { children: React.ReactNode }) {
  return (
    <span className="inline-flex h-9 items-center rounded-[9px] border border-line bg-surface-2 px-3 text-[12px] text-muted">
      {children}
    </span>
  );
}

function Fact({
  icon,
  label,
  value,
}: {
  icon: IconSvgElement;
  label: string;
  value: React.ReactNode;
}) {
  return (
    <div className="min-w-0">
      <p className="flex items-center gap-1.5 text-[11px] leading-4 text-faint">
        <HugeiconsIcon icon={icon} size={13} strokeWidth={1.7} />
        {label}
      </p>
      <p className="tnum mt-0.5 truncate text-[12.5px] leading-5 text-ink">{value}</p>
    </div>
  );
}

/** A percentage already in points, without trailing zeros. */
function points(value: number): string {
  return String(Number(value.toFixed(2)));
}

function MiniFact({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="truncate text-[10.5px] leading-4 text-faint">{label}</dt>
      <dd className="tnum truncate text-[12px] leading-5 text-ink">{value}</dd>
    </div>
  );
}

function Segmented({
  value,
  options,
}: {
  value: string;
  options: readonly { value: string; label: string; disabled?: boolean; hint?: string }[];
}) {
  return (
    <div className="flex h-9 items-center gap-0.5 rounded-[9px] border border-line bg-surface-2 p-0.5">
      {options.map((option) => {
        const active = option.value === value;
        return (
          <span
            key={option.value}
            title={option.hint}
            aria-current={active ? "true" : undefined}
            className={[
              "inline-flex h-full items-center rounded-[7px] px-3 text-[11.5px]",
              active
                ? "bg-accent font-semibold text-accent-ink"
                : option.disabled
                  ? "cursor-not-allowed text-faint/60"
                  : "text-muted",
            ].join(" ")}
          >
            {option.label}
          </span>
        );
      })}
    </div>
  );
}

/* ------------------------------------------------------------------ screen */

const DEFAULT_WORKSPACE = "Local workspace";

export function SettingsScreen({
  mode,
  counts,
  engineVersion,
  timeframe,
  firstRunAt,
  presets,
  env,
}: SettingsScreenProps) {
  const [tab, setTab] = useState<TabId>("account");
  const [motion, setMotion] = usePreference(REDUCE_MOTION_KEY, "false");
  const [pageSize, setPageSize] = usePreference(PAGE_SIZE_KEY, "10");
  const [workspaceName, setWorkspaceName] = usePreference(WORKSPACE_NAME_KEY, DEFAULT_WORKSPACE);
  const [draft, setDraft] = useState("");
  const [editing, setEditing] = useState(false);
  const revision = usePreferenceRevision();
  // Storage lives outside React, so the revision is the only signal that the
  // key count changed; the rule cannot see that through exportPreferences().
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const storedKeys = useMemo(() => Object.keys(exportPreferences()).length, [revision]);
  const [confirmClear, setConfirmClear] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement | null>(null);

  const primary = presets.find((preset) => preset.id === "conservative") ?? presets[0] ?? null;
  const initial = workspaceName.trim().slice(0, 1).toUpperCase() || "S";

  function saveWorkspace() {
    const next = draft.trim() || DEFAULT_WORKSPACE;
    setWorkspaceName(next);
    setEditing(false);
    setToast("Workspace name saved");
  }

  function handleMotion(next: boolean) {
    setMotion(next ? "true" : "false");
    applyMotionPreference(next);
  }

  function handleExport() {
    const payload = {
      workspace: workspaceName,
      exportedAt: new Date().toISOString(),
      preferences: exportPreferences(),
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "strategy-lab-settings.json";
    anchor.click();
    URL.revokeObjectURL(url);
    setToast("Settings exported");
  }

  async function handleImportFile(file: File) {
    try {
      const parsed: unknown = JSON.parse(await file.text());
      if (typeof parsed !== "object" || parsed === null) throw new Error("not an object");
      const source = (parsed as { preferences?: unknown }).preferences ?? parsed;
      if (typeof source !== "object" || source === null) throw new Error("no preferences");

      let written = 0;
      for (const [key, value] of Object.entries(source as Record<string, unknown>)) {
        if (!key.startsWith("sl:") || typeof value !== "string") continue;
        writePreference(key, value);
        written += 1;
      }
      if (written === 0) throw new Error("no sl: keys");
      applyMotionPreference(readPreference(REDUCE_MOTION_KEY, "false") === "true");
      setToast(`Imported ${written} settings`);
    } catch {
      setToast("That file is not a settings export");
    }
  }

  function handleClear() {
    if (!confirmClear) {
      setConfirmClear(true);
      return;
    }
    const removed = clearPreferences();
    applyMotionPreference(false);
    setConfirmClear(false);
    setToast(removed === 0 ? "Nothing was stored" : `Cleared ${removed} settings`);
  }

  async function handleCopyDiagnostics() {
    const payload = {
      build: mode,
      engineVersion,
      timeframe,
      counts,
      environment: {
        coingeckoKey: env.coingecko,
        solanaRpc: env.rpc,
        network: env.network,
        siwsDomain: env.siws,
      },
      preferences: exportPreferences(),
    };
    try {
      await navigator.clipboard.writeText(JSON.stringify(payload, null, 2));
      setToast("Diagnostics copied");
    } catch {
      setToast("The browser blocked clipboard access");
    }
  }

  return (
    <div className="mx-auto w-full max-w-[1420px]">
      <PageHeader
        title="Settings"
        subtitle="Manage this workspace, its data sources and the simulation guardrails."
      />

      <nav aria-label="Settings sections" className="grid grid-cols-2 gap-1.5 pb-4 sm:grid-cols-4 3xl:grid-cols-7">
        {TABS.map((item) => {
          const active = item.id === tab;
          return (
            <button
              key={item.id}
              type="button"
              aria-current={active ? "page" : undefined}
              onClick={() => setTab(item.id)}
              className={[
                "inline-flex h-10 items-center justify-center gap-2 rounded-[10px] border px-3 text-[12.5px] transition-colors",
                active
                  ? "border-accent-line bg-[linear-gradient(180deg,rgba(169,239,74,0.2),rgba(169,239,74,0.08))] font-medium text-ink"
                  : "border-line bg-surface text-muted hover:border-line-strong hover:text-ink",
              ].join(" ")}
            >
              <HugeiconsIcon
                icon={item.icon}
                size={15}
                strokeWidth={1.7}
                className={active ? "text-accent" : "text-faint"}
              />
              <span className="truncate">{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_401px]">
        <div className="min-w-0 space-y-4">
          {tab === "account" ? (
            <>
              <Card>
                <SectionHeader
                  icon={UserCircleIcon}
                  title="Profile & workspace"
                  hint="This build runs without accounts. Everything here belongs to one local workspace."
                  action={
                    editing ? null : (
                      <GhostButton
                        onClick={() => {
                          setDraft(workspaceName);
                          setEditing(true);
                        }}
                      >
                        <HugeiconsIcon icon={PencilEdit01Icon} size={14} strokeWidth={1.7} />
                        Rename
                      </GhostButton>
                    )
                  }
                />

                <div className="mt-4 flex flex-wrap items-center gap-4 border-t border-line pt-4">
                  <span
                    aria-hidden
                    className="grid h-14 w-14 shrink-0 place-items-center rounded-[14px] bg-[linear-gradient(150deg,#63d46f,#1e8f4b)] text-[22px] font-semibold text-[#04160c]"
                  >
                    {initial}
                  </span>

                  <div className="min-w-0 flex-1">
                    {editing ? (
                      <div className="flex flex-wrap items-center gap-2">
                        <label htmlFor="workspace-name" className="sr-only">
                          Workspace name
                        </label>
                        <input
                          id="workspace-name"
                          value={draft}
                          onChange={(event) => setDraft(event.target.value)}
                          maxLength={40}
                          className="h-9 w-[220px] rounded-[9px] border border-line bg-surface-2 px-3 text-[12.5px] text-ink focus:border-accent-line"
                        />
                        <GhostButton onClick={saveWorkspace} className="h-9">
                          Save
                        </GhostButton>
                        <button
                          type="button"
                          onClick={() => setEditing(false)}
                          className="text-[12px] text-faint hover:text-ink"
                        >
                          Cancel
                        </button>
                      </div>
                    ) : (
                      <p className="truncate text-[17px] font-semibold leading-6 tracking-[-0.01em] text-ink">
                        {workspaceName}
                      </p>
                    )}
                    <p className="mt-0.5 text-[11.5px] leading-4 text-faint">
                      Stored in this browser only. No sign-in, no email, no server-side account.
                    </p>
                    <div className="mt-2 flex flex-wrap items-center gap-1.5">
                      <Pill tone="accent">{mode === "fixtures" ? "Fixtures data" : "Live API data"}</Pill>
                      <Pill tone="neutral">
                        <HugeiconsIcon icon={Shield01Icon} size={11} strokeWidth={1.8} />
                        Simulation only
                      </Pill>
                    </div>
                  </div>

                  <dl className="flex w-full flex-wrap gap-x-8 gap-y-3 border-t border-line pt-3 lg:w-auto lg:border-l lg:border-t-0 lg:pl-6 lg:pt-0">
                    <Fact
                      icon={Calendar03Icon}
                      label="First stored run"
                      value={firstRunAt === null ? "none yet" : formatDate(firstRunAt)}
                    />
                    <Fact
                      icon={ServerStack01Icon}
                      label="Engine"
                      value={engineVersion ?? "not reported"}
                    />
                    <Fact icon={Clock01Icon} label="Time zone" value="UTC" />
                  </dl>
                </div>
              </Card>

              <div className="grid gap-4 lg:grid-cols-2">
                <Card>
                  <SectionHeader
                    icon={Moon02Icon}
                    title="Preferences"
                    hint="Applied immediately and remembered by this browser."
                  />
                  <div className="mt-3">
                    <SettingRow
                      icon={Moon02Icon}
                      label="Theme"
                      hint="Only the dark terminal theme ships in this build."
                      control={
                        <Segmented
                          value="dark"
                          options={[
                            { value: "dark", label: "Dark" },
                            { value: "light", label: "Light", disabled: true, hint: "Not in this build" },
                            { value: "system", label: "System", disabled: true, hint: "Not in this build" },
                          ]}
                        />
                      }
                    />
                    <SettingRow
                      icon={SlidersHorizontalIcon}
                      label="Rows per page"
                      hint="Applies to the Runs and Universe tables."
                      control={
                        <div className="flex items-center gap-2">
                          <select
                            aria-label="Rows per page"
                            value={pageSize}
                            onChange={(event) => setPageSize(event.target.value)}
                            className="h-9 rounded-[9px] border border-line bg-surface-2 px-2.5 text-[12px] text-ink hover:border-line-strong focus:border-accent-line"
                          >
                            <option value="8">8</option>
                            <option value="10">10</option>
                            <option value="20">20</option>
                          </select>
                        </div>
                      }
                    />
                    <SettingRow
                      icon={GlobeIcon}
                      label="Number format"
                      hint="Fixed in this build."
                      control={<ValueChip>1,234.56</ValueChip>}
                    />
                    <SettingRow
                      icon={Calendar03Icon}
                      label="Date format"
                      hint="Fixed in this build. Timestamps are UTC."
                      control={<ValueChip>06 Dec 2026, 14:05</ValueChip>}
                    />
                    <SettingRow
                      icon={Coins01Icon}
                      label="Display currency"
                      hint="Every stored result is quoted in USD."
                      control={<ValueChip>USD ($)</ValueChip>}
                    />
                  </div>
                </Card>

                <Card>
                  <SectionHeader
                    icon={Database01Icon}
                    title="Local data"
                    hint={`${storedKeys} preference ${storedKeys === 1 ? "key" : "keys"} stored in this browser.`}
                  />
                  <div className="mt-3">
                    <SettingRow
                      icon={Download01Icon}
                      label="Export settings"
                      hint="Downloads the workspace name and preferences as JSON."
                      control={<GhostButton onClick={handleExport}>Export</GhostButton>}
                    />
                    <SettingRow
                      icon={Upload01Icon}
                      label="Import settings"
                      hint="Restores a file exported from this screen. Unknown keys are ignored."
                      control={
                        <>
                          <input
                            ref={fileRef}
                            type="file"
                            accept="application/json,.json"
                            className="sr-only"
                            onChange={(event) => {
                              const file = event.target.files?.[0];
                              if (file !== undefined) void handleImportFile(file);
                              event.target.value = "";
                            }}
                          />
                          <GhostButton onClick={() => fileRef.current?.click()}>Import</GhostButton>
                        </>
                      }
                    />
                    <SettingRow
                      icon={Delete02Icon}
                      label="Clear local data"
                      hint="Removes every sl: key. Stored runs and candles live on the server and are untouched."
                      control={
                        <GhostButton
                          onClick={handleClear}
                          className={
                            confirmClear
                              ? "border-neg/50 bg-neg/10 text-neg hover:border-neg hover:text-neg"
                              : undefined
                          }
                        >
                          {confirmClear ? "Confirm clear" : "Clear"}
                        </GhostButton>
                      }
                    />
                  </div>
                  {confirmClear ? (
                    <p className="mt-2 flex items-start gap-1.5 text-[11px] leading-4 text-warn">
                      <HugeiconsIcon icon={Alert02Icon} size={13} strokeWidth={1.8} className="mt-px shrink-0" />
                      This clears the workspace name, page size and motion preference. Press Clear again to
                      confirm.
                    </p>
                  ) : null}
                </Card>
              </div>
            </>
          ) : null}

          {tab === "risk" ? (
            <>
              <Card>
                <SectionHeader
                  icon={Shield01Icon}
                  title="Simulation guard"
                  hint="What this build can and cannot do with an account."
                />
                <div className="mt-3">
                  <SettingRow
                    icon={LockIcon}
                    label="Live trading"
                    hint="No order path exists. The only chain write defined here is a memo anchor."
                    control={<Pill tone="warn">Locked off</Pill>}
                  />
                  <SettingRow
                    icon={Activity01Icon}
                    label="Paper worker"
                    hint="Started separately with pnpm worker. Nothing on this screen starts or stops it."
                    control={<Pill tone="neutral">Not running</Pill>}
                  />
                  <SettingRow
                    icon={Wallet01Icon}
                    label="Wallet sign-in"
                    hint="Sign In With Solana is specified but not wired in this build."
                    control={<Pill tone="warn">Not wired</Pill>}
                  />
                  <SettingRow
                    icon={Link01Icon}
                    label="Anchor on Solana"
                    hint="Disabled until a wallet can sign. A run still stores its result hash locally."
                    control={<Pill tone="warn">Disabled</Pill>}
                  />
                </div>
              </Card>

              <Card>
                <SectionHeader
                  icon={SlidersHorizontalIcon}
                  title="Market model"
                  hint="The account model a run is marked against. Every field is hashed into the run manifest."
                  action={
                    primary === null ? null : (
                      <Pill tone={primary.config.market_mode === "margin" ? "warn" : "neutral"}>
                        {primary.config.market_mode === "spot" ? "Spot default" : "Margin default"}
                      </Pill>
                    )
                  }
                />
                <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2.5 border-t border-line pt-3 sm:grid-cols-3">
                  <MiniFact
                    label="Max leverage"
                    value={primary === null ? "n/a" : `${formatNumber(primary.config.max_leverage, 0)}x`}
                  />
                  <MiniFact
                    label="Leverage ceiling"
                    value={primary === null ? "n/a" : `${formatNumber(primary.config.leverage_ceiling, 0)}x`}
                  />
                  <MiniFact
                    label="Maintenance margin"
                    value={primary === null ? "n/a" : `${points(primary.config.maintenance_margin_pct)}%`}
                  />
                  <MiniFact
                    label="Liquidation fee"
                    value={primary === null ? "n/a" : `${formatNumber(primary.config.liquidation_fee_bps, 0)} bps`}
                  />
                  <MiniFact
                    label="Borrow rate"
                    value={
                      primary === null
                        ? "n/a"
                        : `${formatNumber(primary.config.borrow_rate_bps_per_day, 1)} bps/day`
                    }
                  />
                  <MiniFact
                    label="Short selling"
                    value={primary === null ? "n/a" : primary.config.allow_short ? "Allowed" : "Off"}
                  />
                </dl>
                <p className="mt-3 flex items-start gap-1.5 text-[11px] leading-4 text-faint">
                  <HugeiconsIcon icon={InformationCircleIcon} size={13} strokeWidth={1.7} className="mt-px shrink-0" />
                  Liquidation is tested on cross-margin equity at each bar&apos;s adverse extreme, before any stop.
                  Borrow is charged per day on the borrowed leg.
                </p>
              </Card>

              <Card>
                <SectionHeader
                  icon={Rocket01Icon}
                  title="Risk presets"
                  hint="Reference profiles shipped with the engine. A run records the config it used, so changing a preset cannot rewrite a stored result."
                />
                <div className="mt-3 space-y-2.5">
                  {presets.map((preset) => (
                    <div key={preset.id} className="rounded-[12px] border border-line bg-surface-2/60 p-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-[12.5px] font-medium text-ink">{preset.name}</p>
                        <div className="flex items-center gap-1.5">
                          <Pill tone="neutral">{preset.config.market_mode}</Pill>
                          <Pill tone={preset.config.allow_short ? "warn" : "accent"}>
                            {preset.config.allow_short ? "Shorts on" : "Long only"}
                          </Pill>
                        </div>
                      </div>
                      <p className="mt-1 text-[11px] leading-4 text-muted">{preset.description}</p>
                      <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1.5 sm:grid-cols-4">
                        <MiniFact
                          label="Risk per trade"
                          value={`${points(preset.config.risk_per_trade_pct)}%`}
                        />
                        <MiniFact
                          label="Daily loss limit"
                          value={`${points(preset.config.daily_loss_limit_pct)}%`}
                        />
                        <MiniFact
                          label="Max drawdown"
                          value={`${points(preset.config.max_drawdown_pct)}%`}
                        />
                        <MiniFact
                          label="Max leverage"
                          value={`${formatNumber(preset.config.max_leverage, 0)}x`}
                        />
                      </dl>
                    </div>
                  ))}
                </div>
              </Card>
            </>
          ) : null}

          {tab === "workspace" ? (
            <>
              <Card>
                <SectionHeader
                  icon={ChartCandlestickIcon}
                  title="Chart workspace"
                  hint="The chart reads stored candles only. It never fabricates a bar to fill a gap."
                />
                <div className="mt-3">
                  <SettingRow
                    icon={FlashIcon}
                    label="Reduce motion"
                    hint="Stops chart draw-in, sheet transitions and hover lifts. Also honours your system setting."
                    control={
                      <Toggle
                        checked={motion === "true"}
                        onChange={handleMotion}
                        label="Reduce motion"
                      />
                    }
                  />
                  <SettingRow
                    icon={ChartColumnIcon}
                    label="Chart library"
                    hint="Attribution is shown under every chart, as the licence requires."
                    control={<ValueChip>lightweight-charts 5</ValueChip>}
                  />
                  <SettingRow
                    icon={Clock01Icon}
                    label="Stored timeframe"
                    hint="One base timeframe per run. Coarser views are resampled locally."
                    control={<ValueChip>{timeframe ?? "none"}</ValueChip>}
                  />
                  <SettingRow
                    icon={Database01Icon}
                    label="Stored bars"
                    hint={`Across ${counts.series} ${counts.series === 1 ? "pool" : "pools"} with a stored series.`}
                    control={<ValueChip>{formatNumber(counts.bars, 0)}</ValueChip>}
                  />
                </div>
              </Card>

              <Card>
                <SectionHeader
                  icon={Moon02Icon}
                  title="Density"
                  hint="How much of a table fits on screen."
                />
                <div className="mt-3">
                  <SettingRow
                    icon={SlidersHorizontalIcon}
                    label="Rows per page"
                    hint="Applies to the Runs and Universe tables."
                    control={
                      <select
                        aria-label="Rows per page"
                        value={pageSize}
                        onChange={(event) => setPageSize(event.target.value)}
                        className="h-9 rounded-[9px] border border-line bg-surface-2 px-2.5 text-[12px] text-ink hover:border-line-strong focus:border-accent-line"
                      >
                        <option value="8">8</option>
                        <option value="10">10</option>
                        <option value="20">20</option>
                      </select>
                    }
                  />
                  <SettingRow
                    icon={InformationCircleIcon}
                    label="Column visibility"
                    hint="Tables keep one fixed column set so a result is comparable between runs. Not configurable in this build."
                    control={<ValueChip>Fixed</ValueChip>}
                  />
                </div>
              </Card>
            </>
          ) : null}

          {tab === "notifications" ? (
            <Card>
              <SectionHeader
                icon={Notification03Icon}
                title="Notifications"
                hint="In-app only. No email, SMS or push channel is configured."
              />
              <div className="mt-4">
                <EmptyState
                  title="No channels to configure"
                  body="This build has no mail or push backend, so a delivery preference would change nothing. The bell in the header lists events from stored runs; a finished backtest or a tripped risk limit is the only thing it can show."
                />
              </div>
            </Card>
          ) : null}

          {tab === "integrations" ? (
            <Card>
              <SectionHeader
                icon={PlugSocketIcon}
                title="Integrations"
                hint="Configured through server environment variables. Nothing here is editable from the browser."
              />
              <div className="mt-3">
                <SettingRow
                  icon={Coins01Icon}
                  label="CoinGecko"
                  hint="Pool OHLCV, pool discovery and universe builds. Every data screen credits it."
                  control={
                    env.coingecko ? (
                      <Pill tone="pos">Key present</Pill>
                    ) : (
                      <Pill tone="warn">Key absent</Pill>
                    )
                  }
                />
                <SettingRow
                  icon={ServerStack01Icon}
                  label="Solana RPC"
                  hint={
                    env.rpc
                      ? `Configured${env.network === null ? "" : ` for ${env.network}`}. Used by the anchor and its verify page.`
                      : "Not configured. The anchor action stays disabled without it."
                  }
                  control={env.rpc ? <Pill tone="pos">Configured</Pill> : <Pill tone="warn">Absent</Pill>}
                />
                <SettingRow
                  icon={Key01Icon}
                  label="Sign In With Solana"
                  hint={
                    env.siws
                      ? "Domain configured. The wallet adapter itself is not wired in this build."
                      : "No domain configured and no wallet adapter in this build."
                  }
                  control={<Pill tone="warn">Not wired</Pill>}
                />
                <SettingRow
                  icon={Link01Icon}
                  label="Memo anchor"
                  hint="One memo instruction carrying the run hash, signed by the user. Nothing else is sent."
                  control={<Pill tone="neutral">Devnet default</Pill>}
                />
                <SettingRow
                  icon={GlobeIcon}
                  label="Data mode"
                  hint={
                    mode === "fixtures"
                      ? "Serving recorded fixtures. No request leaves the server for market data."
                      : "Serving the live API through the data package, within the call budget."
                  }
                  control={<Pill tone={mode === "fixtures" ? "neutral" : "info"}>{mode}</Pill>}
                />
              </div>
            </Card>
          ) : null}

          {tab === "billing" ? (
            <Card>
              <SectionHeader
                icon={CreditCardIcon}
                title="Billing & plan"
                hint="Nothing is charged for this build."
              />
              <div className="mt-4">
                <EmptyState
                  title="No plans, no checkout"
                  body="Strategy Lab is a hackathon build. There are no paid tiers, no subscription and no payment integration, so there is nothing to bill. Every run, report and export uses your own stored data."
                />
              </div>
            </Card>
          ) : null}

          {tab === "team" ? (
            <Card>
              <SectionHeader
                icon={UserGroupIcon}
                title="Team"
                hint="One workspace, one browser."
              />
              <div className="mt-4">
                <EmptyState
                  title="No members to invite"
                  body="This build has no accounts, roles or invitations. Runs are stored by the server for anyone using this deployment; preferences live in this browser. Sharing a run means sharing its link."
                />
              </div>
            </Card>
          ) : null}
        </div>

        <aside className="min-w-0 space-y-4" aria-label="Workspace summary">
          <Card>
            <SectionHeader
              icon={Rocket01Icon}
              title="This build"
              action={<Pill tone="accent">Active</Pill>}
            />
            <p className="mt-2.5 text-[11.5px] leading-[1.6] text-muted">
              A simulation-only research workspace for Solana DEX pools, including the ones that stopped
              trading. Every number on screen comes from a stored run or a stored candle.
            </p>
            <ul className="mt-3 space-y-2">
              {[
                "Real engine results, no mock metrics",
                "CoinGecko data credited on every screen",
                "No order path, no exchange keys",
                "Wallet anchor disabled until sign-in is wired",
              ].map((line) => (
                <li key={line} className="flex items-start gap-2 text-[11.5px] leading-4 text-muted">
                  <HugeiconsIcon
                    icon={CheckmarkCircle02Icon}
                    size={14}
                    strokeWidth={1.8}
                    className="mt-px shrink-0 text-accent"
                  />
                  {line}
                </li>
              ))}
            </ul>
            <div className="mt-3 rounded-[12px] border border-line bg-surface-2 px-3 py-2.5">
              <div className="flex items-center justify-between gap-2 text-[11px]">
                <span className="text-faint">Engine</span>
                <span className="tnum text-ink">{engineVersion ?? "not reported"}</span>
              </div>
              <div className="mt-1.5 flex items-center justify-between gap-2 text-[11px]">
                <span className="text-faint">Data</span>
                <span className="text-ink">{mode === "fixtures" ? "Fixtures" : "Live API"}</span>
              </div>
            </div>
          </Card>

          <Card>
            <SectionHeader
              icon={Activity01Icon}
              title="Usage"
              hint="Counted from what this deployment actually stores."
            />
            <div className="mt-3 space-y-3">
              <div>
                <div className="flex items-baseline justify-between gap-2">
                  <p className="text-[11.5px] text-muted">Stored runs</p>
                  <p className="tnum text-[12px] text-ink">{counts.runs}</p>
                </div>
                <p className="mt-0.5 text-[10.5px] text-faint">
                  {counts.succeeded} succeeded, {counts.riskEvents} risk{" "}
                  {counts.riskEvents === 1 ? "event" : "events"}
                </p>
              </div>

              <div>
                <div className="flex items-baseline justify-between gap-2">
                  <p className="text-[11.5px] text-muted">Saved strategies</p>
                  <p className="tnum text-[12px] text-ink">{counts.strategies}</p>
                </div>
                <p className="mt-0.5 text-[10.5px] text-faint">{counts.trades} trades across them</p>
              </div>

              <div>
                <div className="flex items-baseline justify-between gap-2">
                  <p className="text-[11.5px] text-muted">Pools with candles</p>
                  <p className="tnum text-[12px] text-ink">
                    {counts.series} of {counts.pools}
                  </p>
                </div>
                <div className="mt-1.5">
                  <ProgressBar value={counts.pools === 0 ? 0 : counts.series / counts.pools} />
                </div>
                <p className="mt-1 text-[10.5px] text-faint">
                  {counts.alive} alive, {counts.dead} dead in the universe
                </p>
              </div>

              <div>
                <div className="flex items-baseline justify-between gap-2">
                  <p className="text-[11.5px] text-muted">Anchored runs</p>
                  <p className="tnum text-[12px] text-ink">
                    {counts.anchored} of {counts.runs}
                  </p>
                </div>
                <div className="mt-1.5">
                  <ProgressBar value={counts.runs === 0 ? 0 : counts.anchored / counts.runs} />
                </div>
                <p className="mt-1 text-[10.5px] text-faint">Anchor needs a wallet signature</p>
              </div>
            </div>
          </Card>

          <Card>
            <SectionHeader icon={FlashIcon} title="Quick actions" />
            <div className="mt-3 grid grid-cols-2 gap-2">
              <GhostButton onClick={handleExport} className="justify-start">
                <HugeiconsIcon icon={Download01Icon} size={14} strokeWidth={1.7} />
                Export
              </GhostButton>
              <GhostButton onClick={() => fileRef.current?.click()} className="justify-start">
                <HugeiconsIcon icon={Upload01Icon} size={14} strokeWidth={1.7} />
                Import
              </GhostButton>
              <GhostButton onClick={handleCopyDiagnostics} className="justify-start">
                <HugeiconsIcon icon={Copy01Icon} size={14} strokeWidth={1.7} />
                Diagnostics
              </GhostButton>
              <GhostButton
                onClick={handleClear}
                className={[
                  "justify-start",
                  confirmClear ? "border-neg/50 bg-neg/10 text-neg hover:border-neg hover:text-neg" : "",
                ].join(" ")}
              >
                <HugeiconsIcon icon={Delete02Icon} size={14} strokeWidth={1.7} />
                {confirmClear ? "Confirm" : "Clear"}
              </GhostButton>
            </div>
            <p className="mt-2 text-[10.5px] leading-4 text-faint">
              Import, export and clear act on this browser only. Stored runs stay on the server.
            </p>
          </Card>
        </aside>
      </div>

      <Toast message={toast} onClose={() => setToast(null)} />
    </div>
  );
}
