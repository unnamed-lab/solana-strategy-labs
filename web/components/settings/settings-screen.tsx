"use client";

import { useRef, useState, type ReactElement } from "react";
import { GuideSettings } from "@/components/lab/quick-guide";
import { PageHeader } from "@/components/shell/page-header";
import { Toggle } from "@/components/ui/kit";
import { Dialog } from "@/components/ui/overlay";
import { Button } from "@/components/ui/primitives";
import type { RiskPreset } from "@/lib/contract";
import { formatDate } from "@/lib/format";
import { PAGE_SIZE_KEY, REDUCE_MOTION_KEY, WORKSPACE_NAME_KEY, applyMotionPreference,
  clearPreferences, exportPreferences, readPreference, usePreference, writePreference } from "@/lib/prefs";

export interface SettingsCounts {
  runs: number; strategies: number; pools: number; alive: number; dead: number;
  series: number; bars: number; anchored: number; succeeded: number; riskEvents: number; trades: number;
}
export interface SettingsScreenProps {
  mode: "fixtures" | "live"; counts: SettingsCounts | null; engineVersion: string | null;
  timeframe: string | null; firstRunAt: number | null; presets: readonly RiskPreset[];
}

export function SettingsScreen({ mode, counts, engineVersion, timeframe, firstRunAt, presets }: SettingsScreenProps): ReactElement {
  const [motion, setMotion] = usePreference(REDUCE_MOTION_KEY, "false");
  const [pageSize, setPageSize] = usePreference(PAGE_SIZE_KEY, "10");
  const [name, setName] = usePreference(WORKSPACE_NAME_KEY, "Local workspace");
  const [draft, setDraft] = useState<string | null>(null);
  const [feedback, setFeedback] = useState("");
  const [confirm, setConfirm] = useState<"clear" | "import" | null>(null);
  const file = useRef<HTMLInputElement>(null);
  const pending = useRef<[string, string][]>([]);

  function save(key: string, value: string, write: (next: string) => void): void {
    write(value);
    setFeedback(readPreference(key, "") === value ? "Preference saved in this browser." : "Your browser could not save this setting. Check storage permissions and retry.");
  }
  function download(): void {
    const data = { workspace: name, exportedAt: new Date().toISOString(), preferences: exportPreferences() };
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    const anchor = document.createElement("a");
    anchor.href = url; anchor.download = "strategy-lab-settings.json"; anchor.click(); URL.revokeObjectURL(url);
  }
  async function readFile(input: File): Promise<void> {
    try {
      const parsed: unknown = JSON.parse(await input.text());
      if (!parsed || typeof parsed !== "object") throw new Error("Invalid file");
      const source = "preferences" in parsed ? parsed.preferences : parsed;
      if (!source || typeof source !== "object") throw new Error("Missing preferences");
      pending.current = Object.entries(source).filter((pair): pair is [string, string] => pair[0].startsWith("sl:") && typeof pair[1] === "string");
      if (!pending.current.length) throw new Error("No settings");
      setConfirm("import");
    } catch { setFeedback("No settings imported. Choose a Strategy Lab settings JSON file."); }
  }
  function applyChanges(): void {
    try {
      if (confirm === "clear") {
        const count = clearPreferences();
        setFeedback(`${count} browser preferences cleared.`);
      } else {
        for (const [key, value] of pending.current) writePreference(key, value);
        setFeedback(pending.current.every(([key, value]) => readPreference(key, "") === value) ? "Settings imported." : "Some settings could not be saved. Check storage permissions.");
      }
      applyMotionPreference(readPreference(REDUCE_MOTION_KEY, "false") === "true");
      setDraft(null);
    } catch { setFeedback("Could not finish updating preferences. Check browser storage permissions."); }
    setConfirm(null);
  }
  async function copyDiagnostics(): Promise<void> {
    try {
      await navigator.clipboard.writeText(JSON.stringify({ mode, counts, engineVersion, timeframe }, null, 2));
      setFeedback("Workspace diagnostics copied.");
    } catch { setFeedback("Clipboard unavailable. Select the values in Workspace data instead."); }
  }
  return <div className="space-y-5">
    <PageHeader title="Settings" subtitle="Personalise your research workspace on this browser." />
    <GuideSettings />
    <div className="workflow-layout">
      <div className="min-w-0 space-y-5">
        <section className="workflow-panel space-y-4">
          <h2 className="text-lg font-semibold">Workspace & display</h2>
          <form className="flex flex-wrap items-end gap-2" onSubmit={event => { event.preventDefault(); save(WORKSPACE_NAME_KEY, draft?.trim() || "Local workspace", setName); setDraft(null); }}>
            <label className="min-w-0 flex-[1_1_15rem] space-y-2 text-sm text-muted"><span>Workspace name</span>
              <input type="text" className="workflow-field" autoComplete="off" maxLength={60} value={draft ?? name} onChange={event => setDraft(event.target.value)} /></label>
            <Button type="submit" disabled={draft === null}>Save name</Button>
            {draft !== null ? <Button onClick={() => setDraft(null)}>Cancel</Button> : null}
          </form>
          <div className="flex items-center justify-between gap-4 border-t border-line pt-4">
            <div><h3 className="font-medium">Reduce motion</h3><p className="mt-1 text-sm text-muted">Turn off chart and panel animations. Your system preference also applies.</p></div>
            <Toggle label="Reduce motion" checked={motion === "true"} onChange={next => save(REDUCE_MOTION_KEY, String(next), setMotion)} />
          </div>
          <label className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
            <span>Rows per page <span className="text-muted">· Runs and Universe</span></span>
            <select className="workflow-field !w-24" aria-label="Rows per page" value={pageSize} onChange={event => save(PAGE_SIZE_KEY, event.target.value, setPageSize)}>
              {[8,10,20].map(size => <option key={size}>{size}</option>)}
            </select>
          </label>
        </section>
        <section className="workflow-panel space-y-3">
          <h2 className="text-lg font-semibold">Browser data</h2>
          <p className="text-sm leading-6 text-muted">Includes preferences, watchlists and local notes. Saved strategies and simulation results stay on the server.</p>
          <div className="flex flex-wrap gap-2">
            <Button onClick={download}>Export settings</Button>
            <input hidden type="file" ref={file} aria-label="Settings file" accept="application/json,.json" onChange={event => {
              const input = event.target.files?.[0]; if (input) void readFile(input); event.target.value = "";
            }} />
            <Button onClick={() => file.current?.click()}>Import settings</Button>
            <Button variant="quiet" className="text-neg" onClick={() => setConfirm("clear")}>Clear browser data</Button>
          </div>
        </section>
        <p role="status" className="text-sm text-muted">{feedback}</p>
      </div>
      <aside className="min-w-0 space-y-5">
        <section className="workflow-panel space-y-3"><h2 className="text-lg font-semibold">Workspace data</h2>
          <p className="text-sm leading-6 text-muted">{mode === "fixtures" ? "Synthetic examples. Real-data checks are unavailable." : "Historical prices are cached. Dates use UTC and results are in USD."}</p>
          {counts ? <dl className="workflow-facts"><div><dt>Completed runs</dt><dd>{counts.succeeded}</dd></div><div><dt>First run</dt><dd>{firstRunAt ? formatDate(firstRunAt) : "No runs"}</dd></div><div><dt>Trades</dt><dd>{counts.trades}</dd></div></dl>
            : <p role="alert" className="text-warn">Workspace statistics could not load. Browser preferences are still available. Reload to retry.</p>}
          <details className="text-sm text-muted"><summary>Diagnostics</summary>
            <p>Last engine: {engineVersion ?? "Not recorded"}. Interval: {timeframe ?? "Not recorded"}.</p>
            {counts ? <p>{counts.series} cached series · {counts.bars} candles · {counts.riskEvents} risk events</p> : null}
            <Button className="mt-2" onClick={() => void copyDiagnostics()}>Copy diagnostics</Button>
          </details>
        </section>
        <details className="workflow-panel text-sm"><summary className="font-semibold">Simulation risk presets</summary>
          <p className="text-muted">Read-only. Each simulation records its own effective limits.</p>
          {!presets.length ? <p>Presets unavailable. Reload to retry.</p> : presets.map(({ id, name: title, config }) => <div className="mt-3 space-y-1 border-t border-line pt-3" key={id}>
            <h3 className="font-medium">{title}</h3><p className="text-muted">{config.market_mode} · {config.max_leverage}× · {config.risk_per_trade_pct}% risk per trade · {config.max_drawdown_pct}% maximum drawdown</p>
            {config.market_mode === "margin" ? <p className="text-muted">{config.borrow_rate_bps_per_day} bps daily borrow · {config.maintenance_margin_pct}% maintenance · {config.liquidation_fee_bps} bps liquidation fee</p> : null}
          </div>)}
        </details>
      </aside>
    </div>
    <Dialog open={confirm !== null} onClose={() => setConfirm(null)} title={confirm === "clear" ? "Clear browser data?" : "Import settings?"}
      description={confirm === "clear" ? "This permanently removes preferences, watchlists and local notes from this browser. Stored runs and strategies are unaffected." : "Matching settings and local notes will be overwritten with values from your file."}>
      <div className="flex flex-wrap justify-end gap-2"><Button onClick={() => setConfirm(null)}>Cancel</Button><Button className="text-warn" onClick={applyChanges}>{confirm === "clear" ? "Confirm clear" : "Confirm import"}</Button></div>
    </Dialog>
  </div>;
}
