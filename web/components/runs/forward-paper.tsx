"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Card, CardHeader, GhostButton, Pill, PrimaryButton } from "@/components/ui/kit";
import type { ZodType } from "zod";

import { ApiErrorSchema } from "@/lib/contract/api";
import {
  ForwardControlRequestSchema,
  ForwardEventsResponseSchema,
  ForwardPositionsResponseSchema,
  ForwardReceiptSchema,
  ForwardSessionDocumentSchema,
  ForwardSessionsResponseSchema,
  ForwardStartRequestSchema,
  ForwardTradesResponseSchema,
  type ForwardSessionDocument,
} from "@/lib/contract/forward-paper";
import { SavedStrategiesSchema, StrategySessionSchema } from "@/lib/contract/saved-strategies";
import { formatTimestamp, formatUsd } from "@/lib/format";

class PaperRequestError extends Error {
  readonly status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function readJson<T>(path: string, schema: ZodType<T>): Promise<T> {
  const response = await fetch(path, { cache: "no-store" });
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const parsed = ApiErrorSchema.safeParse(payload);
    throw new PaperRequestError(
      parsed.success ? parsed.data.error.message : `Request failed (${response.status}).`,
      response.status,
    );
  }
  return schema.parse(payload);
}

async function mutate<T>(
  path: string,
  body: unknown,
  schema: ZodType<T>,
  idempotencyKey?: string,
): Promise<T> {
  const session = StrategySessionSchema.parse(
    await (await fetch("/api/strategies/session", { cache: "no-store" })).json(),
  );
  const headers: Record<string, string> = {
    "content-type": "application/json",
    "x-strategy-csrf": session.csrf_token,
  };
  if (idempotencyKey) headers["idempotency-key"] = idempotencyKey;
  const response = await fetch(path, {
    method: "POST",
    headers,
    body: JSON.stringify(body ?? {}),
    cache: "no-store",
  });
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const parsed = ApiErrorSchema.safeParse(payload);
    throw new PaperRequestError(
      parsed.success ? parsed.data.error.message : `Request failed (${response.status}).`,
      response.status,
    );
  }
  return schema.parse(payload);
}

function shortAddress(value: string): string {
  return value.length > 14 ? `${value.slice(0, 6)}…${value.slice(-4)}` : value;
}

/**
 * Forward paper sessions for the signed-in wallet. Foreground-bound beta:
 * processing happens only when Advance is pressed, from settled cache bars.
 * There is no background worker and no live feed behind this panel.
 */
export function ForwardPaperPanel() {
  const [sessions, setSessions] = useState<ForwardSessionDocument[] | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<ForwardSessionDocument | null>(null);
  const [trades, setTrades] = useState<ReturnType<typeof ForwardTradesResponseSchema.parse>["trades"]>([]);
  const [positions, setPositions] = useState<
    ReturnType<typeof ForwardPositionsResponseSchema.parse>["positions"]
  >([]);
  const [events, setEvents] = useState<ReturnType<typeof ForwardEventsResponseSchema.parse>["events"]>([]);
  const [savedOptions, setSavedOptions] = useState<
    { id: string; label: string; revision: number }[]
  >([]);
  const [savedId, setSavedId] = useState("");
  const [poolId, setPoolId] = useState("");
  const [equity, setEquity] = useState("10000");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [signedOut, setSignedOut] = useState(false);
  const [unavailable, setUnavailable] = useState(false);

  const loadDetail = useCallback(async (id: string) => {
    const [nextDetail, nextTrades, nextPositions, nextEvents] = await Promise.all([
      readJson(`/api/paper/forward-sessions/${encodeURIComponent(id)}`, ForwardSessionDocumentSchema),
      readJson(
        `/api/paper/forward-sessions/${encodeURIComponent(id)}/trades`,
        ForwardTradesResponseSchema,
      ),
      readJson(
        `/api/paper/forward-sessions/${encodeURIComponent(id)}/positions`,
        ForwardPositionsResponseSchema,
      ),
      readJson(
        `/api/paper/forward-sessions/${encodeURIComponent(id)}/events?limit=50`,
        ForwardEventsResponseSchema,
      ),
    ]);
    setDetail(nextDetail);
    setTrades(nextTrades.trades);
    setPositions(nextPositions.positions);
    setEvents(nextEvents.events);
  }, []);

  const loadList = useCallback(async () => {
    try {
      const listed = await readJson("/api/paper/forward-sessions?limit=20", ForwardSessionsResponseSchema);
      setSessions(listed.sessions);
      setSignedOut(false);
      setUnavailable(false);
      const current = listed.sessions[0];
      if (current) {
        setSelectedId(current.id);
        await loadDetail(current.id);
      } else {
        setSelectedId(null);
        setDetail(null);
      }
    } catch (failure) {
      if (failure instanceof PaperRequestError && failure.status === 404) {
        // The paper router is not registered on restricted deployments.
        // That is a deployment fact, not a session failure to alarm about.
        setUnavailable(true);
        setSignedOut(false);
        setSessions([]);
        setError("");
        return;
      }
      setSignedOut(true);
      setSessions([]);
      setError(failure instanceof Error ? failure.message : "Sessions unavailable.");
    }
    try {
      const saved = SavedStrategiesSchema.parse(
        await (await fetch("/api/strategies?limit=100", { cache: "no-store" })).json(),
      );
      const usable = saved.strategies
        .filter((row) => row.archived_at === null)
        .map((row) => ({
          id: row.id,
          label: `${row.document.name} · r${row.revision}`,
          revision: row.revision,
        }));
      setSavedOptions(usable);
      setSavedId((current) => current || usable[0]?.id || "");
    } catch {
      setSavedOptions([]);
    }
  }, [loadDetail]);

  useEffect(() => {
    // Mount-only external data load: every setState runs after a fetch resolves.
    // eslint-disable-next-line react-hooks/set-state-in-effect -- data fetching on mount
    loadList();
  }, [loadList]);

  async function start(): Promise<void> {
    const saved = savedOptions.find((row) => row.id === savedId);
    if (!saved) {
      setError("Choose a saved strategy first.");
      return;
    }
    const parsed = ForwardStartRequestSchema.safeParse({
      saved_id: saved.id,
      revision: saved.revision,
      pool_id: poolId.trim(),
      initial_equity_usd: Number(equity),
    });
    if (!parsed.success) {
      setError("Enter a pool address and a positive virtual equity up to 10,000,000 USD.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const receipt = await mutate(
        "/api/paper/forward-sessions",
        parsed.data,
        ForwardReceiptSchema,
        crypto.randomUUID(),
      );
      setSelectedId(receipt.session_id);
      await loadList();
      await loadDetail(receipt.session_id);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Start failed.");
    } finally {
      setBusy(false);
    }
  }

  async function control(action: "pause" | "resume" | "stop"): Promise<void> {
    if (!detail) return;
    const parsed = ForwardControlRequestSchema.safeParse({ action, revision: detail.revision });
    if (!parsed.success) return;
    setBusy(true);
    setError("");
    try {
      await mutate(
        `/api/paper/forward-sessions/${encodeURIComponent(detail.id)}/controls`,
        parsed.data,
        ForwardReceiptSchema,
        crypto.randomUUID(),
      );
      await loadList();
      await loadDetail(detail.id);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Control failed.");
    } finally {
      setBusy(false);
    }
  }

  async function advance(): Promise<void> {
    if (!detail) return;
    setBusy(true);
    setError("");
    try {
      await mutate(
        `/api/paper/forward-sessions/${encodeURIComponent(detail.id)}/advance`,
        {},
        ForwardSessionDocumentSchema,
      );
      await loadList();
      await loadDetail(detail.id);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Advance failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <CardHeader
        title="Forward paper sessions"
        hint="Simulation only · foreground-bound beta"
        action={<Pill tone="accent">Simulation</Pill>}
      />
      <div className="space-y-3 px-4 pb-4 text-sm leading-6 text-muted">
        <p>
          Paper trading on settled cache bars with the same engine as backtests. Nothing is sent
          to a venue. Processing happens only when you press Advance; there is no background
          worker, so gaps and stale data suspend new entries until Advance reconciles them.
        </p>
        {unavailable ? (
          <p role="status">Forward paper sessions are not available on this deployment.</p>
        ) : signedOut ? (
          <p role="status">
            Sign in with your wallet to start or inspect a forward paper session.{" "}
            <Link className="text-accent hover:underline" href="/access">
              Open access
            </Link>
          </p>
        ) : null}
        {error ? (
          <p role="alert" className="text-neg">
            {error}
          </p>
        ) : null}
        <form
          hidden={unavailable}
          className="grid gap-2 sm:grid-cols-[1fr_1fr_auto_auto]"
          onSubmit={(event) => {
            event.preventDefault();
            void start();
          }}
        >
          <label className="text-[12px] text-faint">
            Saved strategy
            <select
              value={savedId}
              onChange={(event) => setSavedId(event.target.value)}
              className="mt-1 min-h-11 w-full rounded-input border border-line bg-surface px-2 text-sm text-ink"
            >
              {savedOptions.length === 0 ? (
                <option value="">No saved strategies</option>
              ) : (
                savedOptions.map((row) => (
                  <option key={row.id} value={row.id}>
                    {row.label}
                  </option>
                ))
              )}
            </select>
          </label>
          <label className="text-[12px] text-faint">
            Pool address (operator market)
            <input
              value={poolId}
              onChange={(event) => setPoolId(event.target.value)}
              placeholder="Solana pool address"
              className="mt-1 min-h-11 w-full rounded-input border border-line bg-surface px-2 text-sm text-ink"
            />
          </label>
          <label className="text-[12px] text-faint">
            Virtual equity (USD)
            <input
              value={equity}
              onChange={(event) => setEquity(event.target.value)}
              inputMode="decimal"
              className="tnum mt-1 min-h-11 w-full rounded-input border border-line bg-surface px-2 text-sm text-ink"
            />
          </label>
          <div className="flex items-end">
            <PrimaryButton type="submit" disabled={busy || savedOptions.length === 0}>
              {busy ? "Working…" : "Start session"}
            </PrimaryButton>
          </div>
        </form>
        {sessions && sessions.length > 0 ? (
          <div className="flex flex-wrap gap-2">
            {sessions.map((row) => (
              <button
                key={row.id}
                type="button"
                onClick={() => {
                  setSelectedId(row.id);
                  void loadDetail(row.id).catch((failure: unknown) =>
                    setError(failure instanceof Error ? failure.message : "Load failed."),
                  );
                }}
                className={
                  row.id === selectedId
                    ? "min-h-11 rounded-full bg-accent px-3 text-sm font-medium text-accent-ink"
                    : "min-h-11 rounded-full border border-line px-3 text-sm text-ink hover:bg-surface"
                }
              >
                {row.strategy_name} · {row.status}
              </button>
            ))}
          </div>
        ) : null}
        {detail ? (
          <div className="space-y-3">
            <dl className="grid grid-cols-2 gap-2 text-[12px] leading-5 sm:grid-cols-4">
              <div>
                <dt className="text-faint">Status</dt>
                <dd className="text-ink">{detail.status}</dd>
              </div>
              <div>
                <dt className="text-faint">Data</dt>
                <dd className="text-ink">{detail.data_status}</dd>
              </div>
              <div>
                <dt className="text-faint">Pool</dt>
                <dd className="tnum text-ink">{shortAddress(detail.market.pool_id)}</dd>
              </div>
              <div>
                <dt className="text-faint">Last processed</dt>
                <dd className="tnum text-ink">
                  {detail.last_processed_ts === null
                    ? "Not yet"
                    : formatTimestamp(detail.last_processed_ts)}
                </dd>
              </div>
              <div>
                <dt className="text-faint">Cash</dt>
                <dd className="tnum text-ink">{formatUsd(detail.account.cash_usd)}</dd>
              </div>
              <div>
                <dt className="text-faint">Equity</dt>
                <dd className="tnum text-ink">{formatUsd(detail.account.equity_usd)}</dd>
              </div>
              <div>
                <dt className="text-faint">Realised</dt>
                <dd className="tnum text-ink">{formatUsd(detail.account.realised_usd)}</dd>
              </div>
              <div>
                <dt className="text-faint">Fees</dt>
                <dd className="tnum text-ink">{formatUsd(detail.account.fees_usd)}</dd>
              </div>
            </dl>
            <div className="flex flex-wrap gap-2">
              <PrimaryButton onClick={() => void advance()} disabled={busy}>
                Advance settled bars
              </PrimaryButton>
              {detail.status === "running" ? (
                <GhostButton onClick={() => void control("pause")} disabled={busy}>
                  Pause
                </GhostButton>
              ) : null}
              {detail.status === "paused" ? (
                <GhostButton onClick={() => void control("resume")} disabled={busy}>
                  Resume
                </GhostButton>
              ) : null}
              {detail.status === "running" || detail.status === "paused" ? (
                <GhostButton onClick={() => void control("stop")} disabled={busy}>
                  Stop
                </GhostButton>
              ) : null}
            </div>
            {positions.length ? (
              <p>
                Open position: {positions.map((row) => `${row.quantity} ${row.side}`).join(", ")} ·
                mark {formatUsd(positions[0]?.mark_price ?? 0)}
              </p>
            ) : null}
            {trades.length ? (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[520px] text-left text-[12px]">
                  <thead>
                    <tr className="border-y border-line text-faint">
                      <th className="py-2 pr-3 font-medium">Entry</th>
                      <th className="py-2 pr-3 font-medium">Exit</th>
                      <th className="py-2 pr-3 font-medium">PnL</th>
                      <th className="py-2 font-medium">Fees</th>
                    </tr>
                  </thead>
                  <tbody>
                    {trades.map((trade, index) => (
                      <tr key={index} className="border-b border-line">
                        <td className="tnum py-2 pr-3">{formatTimestamp(trade.entry_ts)}</td>
                        <td className="tnum py-2 pr-3">{formatTimestamp(trade.exit_ts)}</td>
                        <td className="tnum py-2 pr-3">{formatUsd(trade.pnl_usd)}</td>
                        <td className="tnum py-2">{formatUsd(trade.fees_usd)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p>No closed trades yet.</p>
            )}
            {events.length ? (
              <ul className="max-h-56 space-y-1 overflow-y-auto text-[12px] leading-5">
                {events.map((event) => (
                  <li key={event.seq}>
                    <span className="text-faint">{formatTimestamp(event.recorded_at)}</span>{" "}
                    <span className="text-ink">{event.kind}</span>{" "}
                    <span className="break-all text-faint">
                      {JSON.stringify(event.payload).slice(0, 160)}
                    </span>
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        ) : null}
      </div>
    </Card>
  );
}
