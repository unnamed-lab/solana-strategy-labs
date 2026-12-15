"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import {
  Archive02Icon,
  ArrowRight01Icon,
  ChartLineIcon,
  Coins01Icon,
  Copy01Icon,
  DashboardSquare01Icon,
  FileChartLineIcon,
  FilterIcon,
  GridViewIcon,
  Layers01Icon,
  ListViewIcon,
  Note01Icon,
  PlayIcon,
  PlusSignIcon,
  Search01Icon,
  Share01Icon,
  StarIcon,
  Target01Icon,
  TrendingUpIcon,
  CheckmarkCircle02Icon,
} from "@hugeicons/core-free-icons";

import { AreaChart } from "@/components/charts/area-chart";
import { Donut } from "@/components/charts/donut";
import { Histogram } from "@/components/charts/histogram";
import { Sparkline } from "@/components/charts/sparkline";
import { PageHeader } from "@/components/shell/page-header";
import { Dialog } from "@/components/ui/overlay";
import { STARTERS } from "@/lib/lab/setup";
import { copyWithFeedback } from "@/lib/clipboard";
import {
  Card,
  CardHeader,
  Dot,
  EmptyState,
  GhostButton,
  Menu,
  Pill,
  PrimaryButton,
  SearchField,
  Select,
  StatCard,
  Tabs,
  Toast,
} from "@/components/ui/kit";
import {
  formatDate,
  formatPercent,
  formatRatio,
  formatTimestamp,
  formatUsd,
  humanise,
  shortHash,
  titleCase,
} from "@/lib/format";
import { ARCHIVED_STRATEGIES_KEY, parseStringList, usePreference } from "@/lib/prefs";
import type { StrategyGroup } from "@/lib/view/runs";
import { equitySeriesFor, tradeReturnBuckets, type RunView } from "@/lib/view/runs";
import { createSavedStrategy, listSavedStrategies, SavedStrategyApiError, updateSavedStrategy } from "@/lib/api/strategies";
import type { SavedStrategy } from "@/lib/contract";

type DetailTab = "overview" | "rules" | "parameters" | "runs" | "analysis" | "notes";
type View = "list" | "grid";
type StatusFilter = "all" | "active" | "drafts" | "archived";

function shortDay(seconds: number): string {
  return new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "UTC" }).format(
    new Date(seconds * 1000),
  );
}

function returnClass(value: number): string {
  if (value > 0) return "text-pos";
  if (value < 0) return "text-neg";
  return "text-muted";
}

function bandsFor(run: RunView): { start: number; end: number; label: string }[] {
  return run.splits
    .filter((split) => split.startTs > 0 && split.endTs > split.startTs)
    .map((split) => ({ start: split.startTs, end: split.endTs, label: titleCase(humanise(split.name)) }));
}

function SummaryStat({
  icon,
  label,
  value,
  tone = "ink",
}: {
  icon: React.ComponentProps<typeof HugeiconsIcon>["icon"];
  label: string;
  value: string;
  tone?: "ink" | "pos" | "neg";
}) {
  const colour = tone === "pos" ? "text-pos" : tone === "neg" ? "text-neg" : "text-ink";
  return (
    <div className="flex min-w-0 items-center gap-2.5 px-3.5 py-3">
      <span aria-hidden className="grid h-8 w-8 shrink-0 place-items-center rounded-[9px] bg-surface-3 text-muted">
        <HugeiconsIcon icon={icon} size={15} strokeWidth={1.7} />
      </span>
      <div className="min-w-0">
        <p className="line-clamp-2 text-[11px] leading-[1.25] text-muted">{label}</p>
        <p className={`tnum truncate text-[18px] font-semibold leading-6 tracking-[-0.01em] ${colour}`}>
          {value}
        </p>
      </div>
    </div>
  );
}

function KeyMetric({ label, value, tone = "ink" }: { label: string; value: string; tone?: "ink" | "pos" | "neg" }) {
  const colour = tone === "pos" ? "text-pos" : tone === "neg" ? "text-neg" : "text-ink";
  return (
    <div className="rounded-[10px] border border-line bg-surface-2 px-3 py-2.5">
      <p className="truncate text-[10.5px] leading-4 text-faint">{label}</p>
      <p className={`tnum mt-0.5 truncate text-[17px] font-semibold leading-6 tracking-[-0.01em] ${colour}`}>
        {value}
      </p>
    </div>
  );
}

function RuleGroup({
  tone,
  title,
  rules,
}: {
  tone: "entry" | "exit";
  title: string;
  rules: { label: string; detail: string }[];
}) {
  const shell =
    tone === "entry"
      ? "border-pos/25 bg-pos/[0.06]"
      : "border-neg/25 bg-neg/[0.06]";
  const icon = tone === "entry" ? "text-pos" : "text-neg";
  return (
    <div className={`rounded-[10px] border px-3 py-2.5 ${shell}`}>
      <p className="flex items-center gap-1.5 text-[11.5px] font-medium text-ink">
        <span className={icon} aria-hidden>
          <HugeiconsIcon icon={tone === "entry" ? ArrowRight01Icon : ArrowRight01Icon} size={12} />
        </span>
        {title}
        <span className="text-[10.5px] font-normal text-faint">({rules.length} condition{rules.length === 1 ? "" : "s"})</span>
      </p>
      <ul className="mt-1.5 space-y-1">
        {rules.map((rule) => (
          <li key={`${rule.label}-${rule.detail}`} className="flex gap-1.5 text-[11.5px] leading-5 text-muted">
            <span aria-hidden className="mt-[7px] h-1 w-1 shrink-0 rounded-full bg-current opacity-60" />
            <span className="min-w-0">
              <span className="text-ink">{rule.detail}</span>
              <span className="text-faint"> — {rule.label}</span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function StrategiesScreen({
  groups,
  mode,
  initialHash,
  runsTruncated = false,
}: {
  groups: StrategyGroup[];
  mode: "fixtures" | "live";
  initialHash: string | null;
  /** True when the backend holds more runs than the loader carried. */
  runsTruncated?: boolean;
}) {
  const router = useRouter();
  const [tab, setTab] = useState<"mine" | "templates">("mine");
  const [toArchive, setToArchive] = useState<SavedStrategy | StrategyGroup | null>(null);
  const [detail, setDetail] = useState<DetailTab>("overview");
  const [view, setView] = useState<View>("list");
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<StatusFilter>("all");
  const [selectedHash, setSelectedHash] = useState<string | null>(
    initialHash !== null && groups.some((group) => group.hash === initialHash)
      ? initialHash
      : (groups[0]?.hash ?? null),
  );
  const [archivedRaw, setArchivedRaw] = usePreference(ARCHIVED_STRATEGIES_KEY, "[]");
  const archived = useMemo(() => new Set(parseStringList(archivedRaw)), [archivedRaw]);
  const [toast, setToast] = useState<string | null>(null);
  const [savedStrategies, setSavedStrategies] = useState<SavedStrategy[]>([]);
  const [savedStatus, setSavedStatus] = useState<"loading" | "ready" | "error">("loading");
  const [savedError, setSavedError] = useState<string | null>(null);
  const [mutatingSavedIds, setMutatingSavedIds] = useState<ReadonlySet<string>>(new Set());
  const [savedActionErrors, setSavedActionErrors] = useState<Readonly<Record<string, string>>>({});
  const savedMutationLock = useRef(new Set<string>());

  async function duplicate(saved: SavedStrategy): Promise<void> {
    if (savedMutationLock.current.has(saved.id)) return;
    savedMutationLock.current.add(saved.id);
    setMutatingSavedIds(current => new Set(current).add(saved.id));
    setSavedActionErrors(current => ({ ...current, [saved.id]: "" }));
    try {
      const name = `${saved.document.name.slice(0, 113)} (copy)`;
      const copy = await createSavedStrategy({ ...saved.document, name }, saved.builder ? { ...saved.builder, name, status: "draft" } : undefined);
      setSavedStrategies(current => [copy, ...current]);
      setToast("Copy saved as a separate draft");
    } catch (failure) {
      setSavedActionErrors(current => ({ ...current, [saved.id]: failure instanceof SavedStrategyApiError ? failure.message : "Could not save the copy. Check your connection and retry." }));
    } finally {
      savedMutationLock.current.delete(saved.id);
      setMutatingSavedIds(current => { const next = new Set(current); next.delete(saved.id); return next; });
    }
  }

  async function refreshSavedStrategies() {
    setSavedStatus("loading");
    setSavedError(null);
    setSavedActionErrors({});
    try {
      setSavedStrategies(await listSavedStrategies());
      setSavedStatus("ready");
    } catch (error) {
      setSavedStatus("error");
      setSavedError(error instanceof SavedStrategyApiError ? error.message : "Saved strategies could not be loaded.");
    }
  }

  async function toggleSavedArchive(saved: SavedStrategy) {
    if (savedMutationLock.current.has(saved.id)) return;
    savedMutationLock.current.add(saved.id);
    setSavedActionErrors((current) => {
      const next = { ...current };
      delete next[saved.id];
      return next;
    });
    setMutatingSavedIds((current) => new Set(current).add(saved.id));
    try {
      const updated = await updateSavedStrategy(saved.id, saved.revision, {
        archived: saved.archived_at === null,
      });
      setSavedStrategies((current) => current.map((item) => item.id === updated.id ? updated : item));
    } catch (error) {
      setSavedActionErrors((current) => ({
        ...current,
        [saved.id]: error instanceof Error ? error.message : "The draft could not be updated. Try again.",
      }));
    } finally {
      savedMutationLock.current.delete(saved.id);
      setMutatingSavedIds((current) => {
        const next = new Set(current);
        next.delete(saved.id);
        return next;
      });
    }
  }

  useEffect(() => {
    let cancelled = false;
    void listSavedStrategies().then((strategies) => {
      if (cancelled) return;
      setSavedStrategies(strategies);
      setSavedStatus("ready");
    }).catch((error: unknown) => {
      if (cancelled) return;
      setSavedStatus("error");
      setSavedError(error instanceof SavedStrategyApiError ? error.message : "Saved strategies could not be loaded.");
    });
    return () => { cancelled = true; };
  }, []);


  function saveNote(value: string) {
    setNote(value);
  }

  function setLocalArchive(hash: string, value: boolean) {
    const local = new Set(archived);
    if (value) local.add(hash);
    else local.delete(hash);
    setArchivedRaw(JSON.stringify([...local]));
  }

  // A browser preference must never override a saved draft, even after a restore in another tab.
  const savedHashes = useMemo(() => new Set(savedStrategies.map(saved => saved.strategy_hash)), [savedStrategies]);
  const savedDrafts = useMemo(() => savedStrategies.filter(saved => saved.archived_at === null), [savedStrategies]);
  const activeDraftHashes = useMemo(() => new Set(savedDrafts.map(saved => saved.strategy_hash)), [savedDrafts]);
  const isArchived = useCallback(
    (hash: string) => savedHashes.has(hash) ? !activeDraftHashes.has(hash) : archived.has(hash),
    [activeDraftHashes, archived, savedHashes],
  );

  const active = savedStatus === "ready" ? groups.filter((group) => !isArchived(group.hash)) : [];
  const hashes = new Set([...savedHashes, ...groups.map(group => group.hash)]);
  const totalStrategies = hashes.size;
  const totalArchived = [...hashes].filter(isArchived).length;

  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return groups.filter((group) => {
      if (savedStatus === "ready" && status === "active" && isArchived(group.hash)) return false;
      if (savedStatus === "ready" && status === "archived" && !isArchived(group.hash)) return false;
      if (status === "drafts") return false;
      if (needle.length === 0) return true;
      return (
        group.name.toLowerCase().includes(needle) ||
        group.latest.poolLabel.toLowerCase().includes(needle) ||
        group.hash.startsWith(needle)
      );
    });
  }, [groups, query, savedStatus, status, isArchived]);

  const visibleSavedStrategies = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return savedStrategies.filter((saved) => {
      if (status === "active") return false;
      if (status === "drafts") {
        if (saved.archived_at !== null) return false;
      } else if (status === "archived" && saved.archived_at === null) {
        return false;
      }
      return needle.length === 0 || [saved.document.name, saved.document.baseTimeframe, saved.strategy_hash, saved.id]
        .some((value) => value.toLowerCase().includes(needle));
    });
  }, [savedStrategies, query, status]);

  const selected = visible.find((group) => group.hash === selectedHash) ?? visible[0] ?? null;
  const [note, setNote] = usePreference(`sl:strategy-note:${selected?.hash ?? ""}`, "");
  const latest = selected?.latest ?? null;

  const bestReturn = active.length === 0 ? null : Math.max(...active.map((group) => group.bestReturn));
  const averageReturn =
    active.length === 0 ? null : active.reduce((total, group) => total + group.averageReturn, 0) / active.length;
  const winRates = active
    .map((group) => group.averageWinRate)
    .filter((value): value is number => value !== null);
  const averageWinRate =
    winRates.length === 0 ? null : winRates.reduce((total, value) => total + value, 0) / winRates.length;
  const averageProfitFactor = (() => {
    const factors = active
      .map((group) => group.latest.profitFactor)
      .filter((value): value is number => value !== null);
    return factors.length === 0 ? null : factors.reduce((total, value) => total + value, 0) / factors.length;
  })();

  const buckets = useMemo(
    () => tradeReturnBuckets(selected === null ? [] : selected.runs),
    [selected],
  );

  return (
    <div className="space-y-4">
      <PageHeader title="Strategies" subtitle={mode === "fixtures"
        ? "Run groups use synthetic examples. Saved drafts still use your workspace."
        : "Edit saved rules or build a new strategy from a starter."} />
      {runsTruncated ? (
        <p role="status" className="rounded-[10px] border border-line bg-surface px-4 py-3 text-[12px] leading-5 text-muted">
          This view groups the 200 most recent runs. Older runs are stored and still open by id, but strategies that appear only in them are not grouped here.
        </p>
      ) : null}
      <Dialog open={!!toArchive} title="Archive this strategy?" onClose={() => setToArchive(null)}>
        <p className="mb-3 text-sm leading-5 text-muted [overflow-wrap:anywhere]">
          {toArchive && ("document" in toArchive
            ? `${toArchive.document.name} will leave the Lab selector. You can restore the saved draft here. Recorded runs stay available.`
            : `Archive the run group for ${toArchive.name} in this browser only. Recorded runs stay available.`)}
        </p>
        <div className="flex flex-wrap justify-end gap-2">
          <GhostButton onClick={() => setToArchive(null)}>Cancel</GhostButton>
          <PrimaryButton onClick={() => {
            if (!toArchive) return;
            if ("document" in toArchive) void toggleSavedArchive(toArchive);
            else setLocalArchive(toArchive.hash, true);
            setToArchive(null);
          }}>Archive strategy</PrimaryButton>
        </div>
      </Dialog>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <Tabs
          items={[
            { id: "mine", label: "My strategies", badge: savedStatus === "ready" ? totalStrategies : undefined },
            { id: "templates", label: "Starter strategies" },
          ]}
          value={tab}
          onChange={(value) => setTab(value as typeof tab)}
        />
        <div className="flex flex-wrap items-center gap-2">
          <SearchField
            value={query}
            onChange={setQuery}
            placeholder="Search strategies"
            label="Search strategies"
            className="w-[220px]"
          />
          <Select
            label="Status"
            value={savedStatus === "ready" ? status : "all"}
            onChange={(value) => setStatus(value as StatusFilter)}
            options={savedStatus !== "ready" ? [{ value: "all", label: "All strategies" }] : [
              { value: "all", label: "All strategies" },
              { value: "active", label: "Active runs" },
              { value: "drafts", label: savedStatus === "ready" ? `Saved drafts (${savedDrafts.length})` : "Saved drafts" },
              { value: "archived", label: "Archived" },
            ]}
            className="w-[152px]"
          />
          <div className="flex items-center gap-1 rounded-[9px] border border-line bg-surface p-1">
            <button
              type="button"
              aria-label="Grid view"
              aria-pressed={view === "grid"}
              onClick={() => setView("grid")}
              className={`grid h-7 w-7 place-items-center rounded-[6px] ${view === "grid" ? "bg-accent-soft text-accent" : "text-faint hover:text-ink"}`}
            >
              <HugeiconsIcon icon={GridViewIcon} size={15} />
            </button>
            <button
              type="button"
              aria-label="List view"
              aria-pressed={view === "list"}
              onClick={() => setView("list")}
              className={`grid h-7 w-7 place-items-center rounded-[6px] ${view === "list" ? "bg-accent-soft text-accent" : "text-faint hover:text-ink"}`}
            >
              <HugeiconsIcon icon={ListViewIcon} size={15} />
            </button>
          </div>
          <PrimaryButton className="min-h-11" onClick={() => router.push("/strategies/new")}>
              <HugeiconsIcon icon={PlusSignIcon} size={15} strokeWidth={2} />
              New strategy
          </PrimaryButton>
        </div>
      </div>

      {tab === "mine" ? (
        <Card padded={false}>
          <div id="saved-strategies" tabIndex={-1}>
            <CardHeader className="px-5 pt-5" title={savedStatus === "ready" ? `Saved strategies (${visibleSavedStrategies.length})` : "Saved strategies"} />
          </div>
          <p className="border-b border-line px-5 py-3 text-sm leading-5 text-muted">Guest drafts are linked to this browser for 30 days. Clearing its cookie removes access.</p>
          <div className="divide-y divide-line/60">
            {savedStatus === "loading" ? (
              <div className="space-y-2 p-4" aria-label="Loading saved strategies" aria-busy="true">
                <div className="h-10 rounded-input bg-surface-2 motion-safe:animate-pulse" />
                <div className="h-10 rounded-input bg-surface-2 motion-safe:animate-pulse" />
              </div>
            ) : savedStatus === "error" ? (
              <div className="flex flex-wrap items-center justify-between gap-3 p-4" role="alert">
                <p className="text-[12px] text-muted">{savedError}</p>
                <GhostButton className="min-h-11" onClick={() => void refreshSavedStrategies()}>Retry</GhostButton>
              </div>
            ) : savedStrategies.length === 0 ? (
              <div className="flex flex-wrap items-center justify-between gap-3 p-4">
                <div>
                  <p className="text-[12px] font-medium text-ink">No saved drafts yet</p>
                  <p className="mt-1 text-[11px] text-muted">Configure indicators, rules and a specific pool in the visual builder.</p>
                </div>
                <GhostButton onClick={() => setTab("templates")}>Browse starters</GhostButton>
              </div>
            ) : visibleSavedStrategies.length === 0 ? (
              <div className="p-4">
                <p className="text-[12px] font-medium text-ink">No saved drafts match</p>
                <p className="mt-1 text-[11px] text-muted">Try another search or status filter.</p>
              </div>
            ) : (
              visibleSavedStrategies.map((saved) => {
                const mutating = mutatingSavedIds.has(saved.id);
                return (
                <div key={saved.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3" aria-busy={mutating}>
                  <div className="min-w-0 basis-full sm:flex-1 sm:basis-0">
                    <p className="truncate text-[13px] font-medium text-ink">{saved.document.name}</p>
                    <p className="tnum mt-1 break-words text-xs text-muted">{saved.document.baseTimeframe} · v{saved.document.version} · revision {saved.revision} · {saved.archived_at !== null ? "Archived" : saved.builder?.status === "ready" ? "Saved" : "Draft"}</p>
                    {savedActionErrors[saved.id] ? <div role="alert" className="mt-1 text-sm text-neg">
                      <p>{savedActionErrors[saved.id]}</p>
                      <GhostButton className="min-h-11" disabled={mutatingSavedIds.size > 0} onClick={() => void refreshSavedStrategies()}>
                        Refresh saved drafts
                      </GhostButton>
                    </div> : null}
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      aria-disabled={mutating}
                      className={`inline-flex min-h-11 items-center justify-center rounded-[9px] border border-line bg-surface px-3.5 text-[12.5px] text-muted hover:border-line-strong hover:text-ink focus-visible:outline-2 focus-visible:outline-accent ${mutating ? "pointer-events-none opacity-50" : ""}`}
                      href={saved.builder ? `/strategies/new?edit=${encodeURIComponent(saved.id)}` : `/lab?strategy=${encodeURIComponent(saved.id)}`}
                      tabIndex={mutating ? -1 : undefined}
                    >
                      {saved.builder ? "Open builder" : "Open in Lab"}
                    </Link>
                    {saved.builder && saved.archived_at === null ? <Link className="inline-flex min-h-11 items-center px-3 text-sm text-accent underline" href={`/lab?strategy=${encodeURIComponent(saved.id)}&pool=${encodeURIComponent(typeof saved.builder.pool_id === "string" ? saved.builder.pool_id : "")}`}>Research in Lab</Link> : null}
                    <GhostButton disabled={mutating} onClick={() => void duplicate(saved)}>Duplicate</GhostButton>
                    <GhostButton disabled={mutating} onClick={() => saved.archived_at === null ? setToArchive(saved) : void toggleSavedArchive(saved)}>{mutating ? "Saving…" : saved.archived_at === null ? "Archive" : "Restore"}</GhostButton>
                  </div>
                </div>
                );
              })
            )}
          </div>
        </Card>
      ) : null}

      {tab !== "mine" ? (
        <Card className="divide-y divide-line">
          {STARTERS.map(item => <div className="flex flex-wrap items-center justify-between gap-3 py-4" key={item.id}>
            <div><h2 className="font-semibold">{item.name}</h2><p className="mt-1 max-w-prose text-sm text-muted">{item.description}</p></div>
            <Link href={`/strategies/new?starter=${item.id}`} className="inline-flex min-h-11 items-center rounded-input border border-line-strong px-4 text-accent hover:bg-surface-2">Use {item.name}</Link>
          </div>)}
        </Card>
      ) : groups.length > 0 ? (
        <>
          <div className="grid gap-2.5 lg:grid-cols-2">
            <Card padded={false} className="grid grid-cols-2 divide-line sm:grid-cols-4 sm:divide-x">
              <SummaryStat icon={Layers01Icon} label="Strategies and drafts" value={savedStatus === "ready" ? String(totalStrategies) : "n/a"} />
              <SummaryStat icon={CheckmarkCircle02Icon} label="Active run strategies" value={savedStatus === "ready" ? String(active.length) : "n/a"} />
              <SummaryStat icon={FileChartLineIcon} label="Saved drafts" value={savedStatus === "ready" ? String(savedDrafts.length) : "n/a"} />
              <SummaryStat icon={Archive02Icon} label="Archived records" value={savedStatus === "ready" ? String(totalArchived) : "n/a"} />
            </Card>
            <Card padded={false} className="grid grid-cols-2 divide-line sm:grid-cols-4 sm:divide-x">
              <SummaryStat
                icon={TrendingUpIcon}
                label="Best return"
                value={bestReturn === null ? "n/a" : formatPercent(bestReturn)}
                tone="pos"
              />
              <SummaryStat
                icon={ChartLineIcon}
                label="Avg. return"
                value={averageReturn === null ? "n/a" : formatPercent(averageReturn)}
                tone="pos"
              />
              <SummaryStat
                icon={Target01Icon}
                label="Win rate (avg)"
                value={averageWinRate === null ? "n/a" : formatPercent(averageWinRate, 1, false)}
              />
              <SummaryStat
                icon={Coins01Icon}
                label="Profit factor (avg)"
                value={formatRatio(averageProfitFactor)}
              />
            </Card>
          </div>

          {view === "grid" ? (
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {visible.map((group) => {
                const run = group.latest;
                return (
                  <Card key={group.hash} className="flex flex-col gap-3">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="truncate text-[14px] font-semibold text-ink">{group.name}</p>
                        <p className="mt-0.5 flex items-center gap-1.5 text-[11px] text-faint">
                          <span>{group.timeframe}</span>
                          <span aria-hidden>·</span>
                          <span>v{group.version}</span>
                          <span aria-hidden>·</span>
                          <span>{group.runs.length} run{group.runs.length === 1 ? "" : "s"}</span>
                        </p>
                      </div>
                      {savedStatus !== "ready" ? null : isArchived(group.hash) ? <Pill tone="neutral">Archived</Pill> : <Pill tone="accent">Active</Pill>}
                    </div>
                    <div className="flex items-end justify-between gap-2">
                      <div>
                        <p className={`tnum text-[20px] font-semibold leading-6 ${returnClass(run.totalReturn)}`}>
                          {formatPercent(run.totalReturn)}
                        </p>
                        <p className="text-[10.5px] text-faint">latest run, <span className="tnum">{formatDate(run.createdAt)}</span></p>
                      </div>
                      <Sparkline
                        values={equitySeriesFor(run).map((point) => point.value)}
                        width={92}
                        height={34}
                        stroke={run.totalReturn >= 0 ? "#a9ef4a" : "#ff6172"}
                      />
                    </div>
                    <div className="flex items-center gap-2">
                      <GhostButton
                        className="flex-1"
                        onClick={() => {
                          setSelectedHash(group.hash);
                          setView("list");
                          setDetail("overview");
                        }}
                      >
                        Open
                      </GhostButton>
                      <Link href="/lab" className="flex-1">
                        <PrimaryButton className="w-full">
                          <HugeiconsIcon icon={PlayIcon} size={13} />
                          Run
                        </PrimaryButton>
                      </Link>
                    </div>
                  </Card>
                );
              })}
            </div>
          ) : (
            <div className="grid gap-4 xl:grid-cols-[340px_minmax(0,1fr)]">
              <Card padded={false} className="flex min-w-0 flex-col">
                <div className="flex items-center justify-between gap-2 border-b border-line px-4 py-3">
                  <h2 className="text-[14px] font-medium text-ink">All strategies ({visible.length})</h2>
                  <span className="text-[11px] text-faint">Recently updated</span>
                </div>

                <ul className="divide-y divide-line/60">
                  {visible.map((group) => {
                    const run = group.latest;
                    const isSelected = selected?.hash === group.hash;
                    return (
                      <li key={group.hash}>
                        <button
                          type="button"
                          aria-pressed={isSelected}
                          onClick={() => setSelectedHash(group.hash)}
                          className={[
                            "flex w-full items-center gap-3 px-3 py-3 text-left transition-colors",
                            isSelected ? "bg-accent-soft" : "hover:bg-surface-2",
                          ].join(" ")}
                        >
                          <span
                            aria-hidden
                            className={`grid h-9 w-9 shrink-0 place-items-center rounded-[10px] ${isSelected ? "bg-accent/15 text-accent" : "bg-surface-3 text-muted"}`}
                          >
                            <HugeiconsIcon icon={isSelected ? TrendingUpIcon : ChartLineIcon} size={17} />
                          </span>
                          <span className="min-w-0 flex-1">
                            <span className="flex items-center gap-1.5">
                              <span className="truncate text-[13.5px] font-semibold text-ink">{group.name}</span>
                            </span>
                            <span className="mt-0.5 flex items-center gap-1.5">
                              <span className="rounded-full border border-line bg-surface-2 px-1.5 text-[10px] text-muted">
                                {group.timeframe}
                              </span>
                              <span className="rounded-full border border-line bg-surface-2 px-1.5 text-[10px] text-faint">
                                v{group.version}
                              </span>
                            </span>
                          </span>
                          <span className="flex shrink-0 flex-col items-end gap-1">
                            <span className={`tnum text-[12.5px] font-medium ${returnClass(run.totalReturn)}`}>
                              {formatPercent(run.totalReturn)}
                            </span>
                            {savedStatus !== "ready" ? null : isArchived(group.hash) ? (
                              <Pill tone="neutral">Archived</Pill>
                            ) : (
                              <Pill tone="accent">Active</Pill>
                            )}
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </ul>

                {visible.length === 0 ? (
                  <div className="p-4">
                    <EmptyState
                      title={status === "drafts" ? "Saved drafts are listed above" : "Nothing matches"}
                      body={
                        status === "drafts"
                          ? "This panel shows completed run history. Open a saved draft in the Lab to edit or run it."
                          : "Clear the search or switch the status filter."
                      }
                    />
                  </div>
                ) : null}

                <div className="mt-auto flex items-center justify-between border-t border-line px-4 py-2.5">
                  <p className="text-[11px] text-faint">
                    {visible.length} of {groups.length}
                  </p>
                  <div className="flex items-center gap-1">
                    <span className="grid h-7 w-7 place-items-center rounded-md bg-accent text-[11.5px] font-semibold text-accent-ink">
                      1
                    </span>
                  </div>
                </div>
              </Card>

              {selected === null || latest === null ? (
                <Card>
                  <EmptyState
                    title="No strategy selected"
                    body="Pick a strategy on the left to read its rules, parameters and run history."
                  />
                </Card>
              ) : (
                <Card padded={false} className="min-w-0">
                  <div className="border-b border-line px-5 pb-3 pt-4">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="min-w-0">
                        <h2 className="flex items-center gap-2 text-[22px] font-semibold leading-7 tracking-[-0.02em] text-ink">
                          {selected.name}
                          <span className="text-faint" aria-hidden>
                            <HugeiconsIcon icon={StarIcon} size={16} />
                          </span>
                        </h2>
                        <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[11.5px] text-faint">
                          <span className="rounded-full border border-line bg-surface-2 px-2 py-0.5 text-muted">
                            {latest.timeframe}
                          </span>
                          <span className="rounded-full border border-line bg-surface-2 px-2 py-0.5 text-muted">
                            v{selected.version}
                          </span>
                          <span>Updated <span className="tnum">{formatTimestamp(latest.createdAt)}</span></span>
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        <GhostButton
                          disabled={latest.strategy.raw === null}
                          onClick={() => void copyWithFeedback(JSON.stringify(latest.strategy.raw, null, 2), "Strategy JSON copied", setToast)}
                        >
                          <HugeiconsIcon icon={Copy01Icon} size={14} />
                          Copy JSON
                        </GhostButton>
                        <GhostButton
                          onClick={() => {
                            const url = `${window.location.origin}/strategies?strategy=${selected.hash}`;
                            void copyWithFeedback(url, "Share link copied", setToast);
                          }}
                        >
                          <HugeiconsIcon icon={Share01Icon} size={14} />
                          Share
                        </GhostButton>
                        {savedStatus === "ready" && (savedHashes.has(selected.hash) ? (
                          <GhostButton onClick={() => {
                            setStatus("all");
                            setQuery(selected.hash);
                            document.getElementById("saved-strategies")?.focus();
                          }}>Manage saved drafts</GhostButton>
                        ) : (
                          <GhostButton onClick={() => isArchived(selected.hash) ? setLocalArchive(selected.hash, false) : setToArchive(selected)}>
                            <HugeiconsIcon icon={Archive02Icon} size={14} />
                            {isArchived(selected.hash) ? "Restore in browser" : "Archive in browser"}
                          </GhostButton>
                        ))}
                        <Menu
                          label="More strategy actions"
                          items={[
                            {
                              label: "Copy strategy hash",
                              icon: Copy01Icon,
                              onSelect: () => void copyWithFeedback(selected.hash, "Strategy hash copied", setToast),
                            },
                            {
                              label: "Open in the Lab",
                              icon: PlayIcon,
                              onSelect: () => {
                                router.push("/lab");
                              },
                            },
                          ]}
                        />
                      </div>
                    </div>

                    <div className="mt-3">
                      <Tabs
                        size="sm"
                        items={[
                          { id: "overview", label: "Overview" },
                          { id: "rules", label: "Rules" },
                          { id: "parameters", label: "Parameters" },
                          { id: "runs", label: "Runs", badge: selected.runs.length },
                          { id: "analysis", label: "Analysis" },
                          { id: "notes", label: "Notes" },
                        ]}
                        value={detail}
                        onChange={(value) => setDetail(value as DetailTab)}
                      />
                    </div>
                  </div>

                  <div className="p-4">
                    {detail === "overview" ? (
                      <div className="grid gap-3 xl:grid-cols-[minmax(0,1fr)_320px]">
                        <div className="min-w-0 space-y-3">
                          <div className="rounded-[12px] border border-line bg-surface-2 p-3">
                            <div className="flex items-center justify-between">
                              <p className="text-[12px] font-medium text-ink">
                                Performance <span className="font-normal text-faint">(equity of #{latest.code})</span>
                              </p>
                              <span className="text-[10px] text-faint">{latest.bars} bars · {latest.timeframe}</span>
                            </div>
                            <div className="mt-2">
                              <AreaChart
                                points={equitySeriesFor(latest)}
                                height={186}
                                formatValue={formatUsd}
                                formatTick={(value) => `${(value / 1000).toFixed(1)}K`}
                                formatTime={shortDay}
                                bands={bandsFor(latest)}
                                tickCount={5}
                              />
                            </div>
                          </div>

                          <div className="grid gap-3 md:grid-cols-2">
                            <div className="rounded-[12px] border border-line bg-surface-2 p-3">
                              <p className="text-[12px] font-medium text-ink">Strategy summary</p>
                              <p className="mt-1.5 text-[11.5px] leading-5 text-muted">
                                {latest.strategy.entry[0]?.detail ?? "No entry rule stored"}
                                {latest.strategy.exit[0] ? `; exit when ${latest.strategy.exit[0].detail}.` : "."}
                              </p>
                              <dl className="mt-3 divide-y divide-line/70">
                                {[
                                  { label: "Markets", value: `${latest.allocatedPools} Solana DEX pool${latest.allocatedPools === 1 ? "" : "s"}` },
                                  { label: "Timeframe", value: latest.timeframe },
                                  { label: "Direction", value: titleCase(latest.direction) },
                                  {
                                    label: "Leverage",
                                    value:
                                      latest.leverage > 0
                                        ? `${latest.leverage.toFixed(0)}×`
                                        : "not recorded",
                                  },
                                  { label: "Account model", value: latest.assumptions.find((item) => item.label === "Account model")?.value ?? "n/a" },
                                ].map((row) => (
                                  <div key={row.label} className="flex items-center justify-between gap-3 py-1.5">
                                    <dt className="text-[11px] text-faint">{row.label}</dt>
                                    <dd className="tnum text-right text-[11px] text-ink">{row.value}</dd>
                                  </div>
                                ))}
                              </dl>
                            </div>

                            <div className="rounded-[12px] border border-line bg-surface-2 p-3">
                              <p className="text-[12px] font-medium text-ink">Rules (summary)</p>
                              <div className="mt-2 space-y-2">
                                <RuleGroup
                                  tone="entry"
                                  title="Entry"
                                  rules={latest.strategy.entry}
                                />
                                <RuleGroup
                                  tone="exit"
                                  title="Exit (TP / SL)"
                                  rules={[
                                    ...latest.strategy.stops.map((stop) => ({ label: stop.label, detail: stop.value })),
                                    ...latest.strategy.exit,
                                  ]}
                                />
                              </div>
                            </div>
                          </div>
                        </div>

                        <div className="min-w-0 space-y-3">
                          <div className="rounded-[12px] border border-line bg-surface-2 p-3">
                            <p className="text-[12px] font-medium text-ink">Key metrics</p>
                            <div className="mt-2 grid grid-cols-2 gap-2">
                              <KeyMetric label="Total return" value={formatPercent(latest.totalReturn)} tone={latest.totalReturn >= 0 ? "pos" : "neg"} />
                              <KeyMetric label="Ending equity" value={formatUsd(latest.endingEquity)} />
                              <KeyMetric label="Max drawdown" value={formatPercent(latest.maxDrawdown)} tone="neg" />
                              <KeyMetric label="Profit factor" value={formatRatio(latest.profitFactor)} />
                            </div>
                            <div className="mt-2 grid grid-cols-3 gap-2">
                              <KeyMetric label="Trades" value={String(latest.trades)} />
                              <KeyMetric label="Win rate" value={latest.winRate === null ? "n/a" : formatPercent(latest.winRate, 1, false)} />
                              <KeyMetric label="Expect. payoff" value={latest.expectedPayoff === null ? "n/a" : formatUsd(latest.expectedPayoff)} />
                            </div>
                          </div>

                          <div className="rounded-[12px] border border-line bg-surface-2 p-3">
                            <p className="text-[12px] font-medium text-ink">Return distribution</p>
                            <div className="mt-2 flex items-center gap-2">
                              <div className="min-w-0 flex-1">
                                <Histogram buckets={buckets} height={118} formatCount={(value) => String(value)} />
                              </div>
                              {latest.winRate === null ? <span className="text-sm text-muted">Win rate n/a</span> : <Donut
                                segments={[
                                  { value: latest.winRate, colour: "var(--accent)", label: "Wins" },
                                  { value: 1 - latest.winRate, colour: "var(--surface-3)", label: "Other trades" },
                                ]}
                                label={`${(latest.winRate * 100).toFixed(1)}%`}
                                caption="Latest win rate"
                                size={92}
                              />}
                            </div>
                          </div>

                          <Link href="/lab" className="block">
                            <PrimaryButton className="h-10 w-full">
                              <HugeiconsIcon icon={PlayIcon} size={15} />
                              Run backtest
                            </PrimaryButton>
                          </Link>
                        </div>
                      </div>
                    ) : null}

                    {detail === "rules" ? (
                      <div className="grid gap-3 md:grid-cols-2">
                        <div className="rounded-[12px] border border-line bg-surface-2 p-3">
                          <p className="text-[12px] font-medium text-ink">Entry conditions</p>
                          <div className="mt-2 space-y-2">
                            {latest.strategy.entry.length === 0 ? (
                              <p className="text-[11.5px] text-faint">No entry rule stored.</p>
                            ) : (
                              latest.strategy.entry.map((rule) => (
                                <RuleGroup key={rule.label} tone="entry" title={rule.label} rules={[rule]} />
                              ))
                            )}
                          </div>
                        </div>
                        <div className="rounded-[12px] border border-line bg-surface-2 p-3">
                          <p className="text-[12px] font-medium text-ink">Exit conditions</p>
                          <div className="mt-2 space-y-2">
                            {latest.strategy.exit.length === 0 ? (
                              <p className="text-[11.5px] text-faint">No rule-based exit stored.</p>
                            ) : (
                              latest.strategy.exit.map((rule) => (
                                <RuleGroup key={rule.label} tone="exit" title={rule.label} rules={[rule]} />
                              ))
                            )}
                            {latest.strategy.stops.length > 0 ? (
                              <RuleGroup
                                tone="exit"
                                title="Stops"
                                rules={latest.strategy.stops.map((stop) => ({ label: stop.label, detail: stop.value }))}
                              />
                            ) : null}
                          </div>
                        </div>
                        <div className="md:col-span-2">
                          <p className="mb-1.5 text-[11px] text-faint">Canonical rule document</p>
                          <pre className="scroll-slim max-h-[320px] overflow-auto rounded-[10px] border border-line bg-[#04100b] p-3 text-[10.5px] leading-4 text-muted">
{JSON.stringify(latest.strategy.raw, null, 2)}
                          </pre>
                        </div>
                      </div>
                    ) : null}

                    {detail === "parameters" ? (
                      <div className="grid gap-3 md:grid-cols-2">
                        <div className="rounded-[12px] border border-line bg-surface-2 p-3">
                          <p className="text-[12px] font-medium text-ink">Sizing and stops</p>
                          <dl className="mt-2 divide-y divide-line/70">
                            {[...latest.strategy.sizing, ...latest.strategy.stops].map((row) => (
                              <div key={row.label} className="flex items-center justify-between gap-3 py-1.5">
                                <dt className="text-[11px] text-faint">{row.label}</dt>
                                <dd className="tnum text-[11px] text-ink">{row.value}</dd>
                              </div>
                            ))}
                            {latest.strategy.sizing.length + latest.strategy.stops.length === 0 ? (
                              <p className="py-2 text-[11.5px] text-faint">Nothing stored.</p>
                            ) : null}
                          </dl>
                        </div>
                        <div className="rounded-[12px] border border-line bg-surface-2 p-3">
                          <p className="text-[12px] font-medium text-ink">Run assumptions</p>
                          <dl className="mt-2 divide-y divide-line/70">
                            {latest.assumptions.map((row) => (
                              <div key={row.label} className="flex items-start justify-between gap-3 py-1.5">
                                <dt className="text-[11px] text-faint">{row.label}</dt>
                                <dd className="tnum max-w-[60%] text-right text-[11px] text-ink">{row.value}</dd>
                              </div>
                            ))}
                          </dl>
                        </div>
                      </div>
                    ) : null}

                    {detail === "runs" ? (
                      <div className="overflow-x-auto rounded-[12px] border border-line">
                        <table className="w-full min-w-[720px] border-collapse text-[12px]">
                          <thead>
                            <tr className="border-b border-line text-left text-[11px] text-faint">
                              <th className="px-3 py-2 font-medium">Run</th>
                              <th className="px-3 py-2 font-medium">Pool</th>
                              <th className="px-3 py-2 text-right font-medium">Return</th>
                              <th className="px-3 py-2 text-right font-medium">Max DD</th>
                              <th className="px-3 py-2 text-right font-medium">Trades</th>
                              <th className="px-3 py-2 font-medium">Status</th>
                              <th className="px-3 py-2 font-medium">Date</th>
                            </tr>
                          </thead>
                          <tbody>
                            {selected.runs.map((run) => (
                              <tr key={run.id} className="border-b border-line/60 last:border-0">
                                <td className="tnum px-3 py-2 text-muted">#{run.code}</td>
                                <td className="px-3 py-2 text-ink">{run.poolLabel}</td>
                                <td className={`tnum px-3 py-2 text-right ${returnClass(run.totalReturn)}`}>
                                  {formatPercent(run.totalReturn)}
                                </td>
                                <td className="tnum px-3 py-2 text-right text-neg">{formatPercent(run.maxDrawdown)}</td>
                                <td className="tnum px-3 py-2 text-right text-muted">{run.trades}</td>
                                <td className="px-3 py-2">
                                  <Pill tone={run.status === "succeeded" ? "pos" : run.status === "failed" ? "neg" : "warn"}>
                                    <Dot tone={run.status === "succeeded" ? "pos" : run.status === "failed" ? "neg" : "warn"} />
                                    {run.status === "succeeded" ? "Completed" : humanise(run.status)}
                                  </Pill>
                                </td>
                                <td className="tnum px-3 py-2 text-faint">{formatDate(run.createdAt)}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : null}

                    {detail === "analysis" ? (
                      <div className="grid gap-3 md:grid-cols-2">
                        <div className="rounded-[12px] border border-line bg-surface-2 p-3">
                          <p className="text-[12px] font-medium text-ink">Split performance</p>
                          <table className="mt-2 w-full border-collapse text-[11.5px]">
                            <thead>
                              <tr className="text-left text-[10.5px] text-faint">
                                <th className="py-1 font-medium">Segment</th>
                                <th className="py-1 text-right font-medium">Return</th>
                                <th className="py-1 text-right font-medium">Max DD</th>
                                <th className="py-1 text-right font-medium">Trades</th>
                                <th className="py-1 text-right font-medium">Win rate</th>
                              </tr>
                            </thead>
                            <tbody>
                              {latest.splits.map((split) => (
                                <tr key={split.name} className="border-t border-line/60">
                                  <td className="py-1.5 text-muted">{titleCase(humanise(split.name))}</td>
                                  <td className={`tnum py-1.5 text-right ${returnClass(split.totalReturn)}`}>
                                    {formatPercent(split.totalReturn)}
                                  </td>
                                  <td className="tnum py-1.5 text-right text-neg">{formatPercent(split.maxDrawdown)}</td>
                                  <td className="tnum py-1.5 text-right text-muted">{split.trades}</td>
                                  <td className="tnum py-1.5 text-right text-muted">
                                    {split.winRate === null ? "n/a" : formatPercent(split.winRate, 1, false)}
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                          <p className="mt-2 text-[10.5px] leading-4 text-faint">
                            {latest.splits.some(split => split.name === "outOfSample")
                              ? "Out of sample covers the final time segment."
                              : "No out-of-sample segment was recorded."} A segment with fewer than 30 trades is low confidence.
                          </p>
                        </div>
                        <div className="rounded-[12px] border border-line bg-surface-2 p-3">
                          <p className="text-[12px] font-medium text-ink">Trade outcomes</p>
                          <div className="mt-2">
                            <Histogram buckets={buckets} height={150} formatCount={(value) => String(value)} />
                          </div>
                          <p className="mt-2 text-[10.5px] leading-4 text-faint">
                            Return on notional for {buckets.reduce((count, bucket) => count + bucket.value, 0)} of {selected.totalTrades} trades across these runs.
                          </p>
                        </div>
                      </div>
                    ) : null}

                    {detail === "notes" ? (
                      <div>
                        <label htmlFor="strategy-note" className="text-[11px] text-muted">
                          Notes for {selected.name}
                        </label>
                        <textarea
                          id="strategy-note"
                          value={note}
                          onChange={(event) => saveNote(event.target.value)}
                          rows={10}
                          placeholder="Why this setup, what you expect, and what would make you stop running it."
                          className="mt-1.5 w-full resize-none rounded-[10px] border border-line bg-surface-2 px-3 py-2 text-[12px] leading-5 text-ink placeholder:text-faint focus:border-accent-line"
                        />
                        <p className="mt-1.5 flex items-center gap-1.5 text-[10.5px] text-faint">
                          <HugeiconsIcon icon={Note01Icon} size={12} />
                          Saved in this browser, keyed by strategy hash {shortHash(selected.hash, 12)}.
                        </p>
                      </div>
                    ) : null}
                  </div>
                </Card>
              )}
            </div>
          )}
        </>
      ) : null}

      <Toast message={toast} onClose={() => setToast(null)} />
    </div>
  );
}
