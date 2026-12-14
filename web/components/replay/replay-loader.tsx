"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import type { ReplayData, ReplayDescriptor } from "@/lib/contract/replay";
import { createReplaySessionGuard, fetchReplayData, ReplayTooLargeError, type ReplayAuthContext, type ReplaySessionHost } from "@/lib/replay/load";

import { ReplayScreen } from "./replay-screen";

type LoadState = { kind: "loading"; loaded: number } | { kind: "error"; message: string; tooLarge: boolean } | { kind: "ready"; data: ReplayData };

export function ReplayLoader({ descriptor, auth }: { descriptor: ReplayDescriptor; auth: ReplayAuthContext }): React.JSX.Element {
  const [attempt, setAttempt] = useState(0);
  return <ReplayLoadAttempt key={`${descriptor.run_id}:${descriptor.artifact_hash}:${auth.binding ?? "public"}:${attempt}`} descriptor={descriptor} auth={auth} onRetry={() => setAttempt((value) => value + 1)} />;
}

function sessionHost(): ReplaySessionHost {
  return {
    isActive: () => !document.hidden && document.hasFocus(),
    now: Date.now,
    setTimer: (callback, delay) => setTimeout(callback, delay),
    clearTimer: (timer) => window.clearTimeout(timer),
    subscribe: (listener) => {
      const suspend = (): void => listener("suspend");
      const resume = (): void => listener("resume");
      const change = (): void => listener("change");
      const visibility = (): void => listener(document.hidden ? "suspend" : "resume");
      window.addEventListener("blur", suspend);
      window.addEventListener("pagehide", suspend);
      window.addEventListener("focus", resume);
      window.addEventListener("pageshow", resume);
      window.addEventListener("storage", change);
      window.addEventListener("sslab:auth-changed", change);
      document.addEventListener("visibilitychange", visibility);
      let channel: BroadcastChannel | null = null;
      try {
        if (typeof BroadcastChannel !== "undefined") { channel = new BroadcastChannel("sslab-auth"); channel.addEventListener("message", change); }
      } catch { /* Polling and focus remain authoritative when channels are unavailable. */ }
      return () => {
        window.removeEventListener("blur", suspend);
        window.removeEventListener("pagehide", suspend);
        window.removeEventListener("focus", resume);
        window.removeEventListener("pageshow", resume);
        window.removeEventListener("storage", change);
        window.removeEventListener("sslab:auth-changed", change);
        document.removeEventListener("visibilitychange", visibility);
        channel?.close();
      };
    },
  };
}

function ReplayLoadAttempt({ descriptor, auth, onRetry }: { descriptor: ReplayDescriptor; auth: ReplayAuthContext; onRetry: () => void }): React.JSX.Element {
  const [state, setState] = useState<LoadState>({ kind: "loading", loaded: 0 });
  const guard = useRef<ReturnType<typeof createReplaySessionGuard> | null>(null);
  const checkingAction = useRef(false);
  useEffect(() => {
    let abort: AbortController | null = null;
    let active = true;
    function clear(): void {
      abort?.abort();
      abort = null;
      checkingAction.current = false;
      if (active) setState({ kind: "loading", loaded: 0 });
    }
    async function load(): Promise<void> {
      const request = new AbortController();
      abort = request;
      try {
        const data = await fetchReplayData(descriptor, request.signal, (loaded) => {
          if (active && !request.signal.aborted) setState(old => old.kind === "loading" ? { kind: "loading", loaded } : old);
        }, auth, prefix => {
          if (active && !request.signal.aborted) setState({ kind: "ready", data: prefix });
        });
        const authorised = await guard.current?.revalidate();
        if (authorised && active && !request.signal.aborted) setState({ kind: "ready", data });
      } catch (error) {
        if (active && !request.signal.aborted) setState({ kind: "error", message: error instanceof Error ? error.message : "The replay could not be loaded.", tooLarge: error instanceof ReplayTooLargeError });
      }
    }
    const attached = createReplaySessionGuard(descriptor, auth, sessionHost(), {
      suspend: clear,
      validated: () => { clear(); void load(); },
      failed: (error) => { clear(); if (active) setState({ kind: "error", message: error.message, tooLarge: false }); },
    });
    guard.current = attached;
    return () => { active = false; abort?.abort(); attached.dispose(); if (guard.current === attached) guard.current = null; };
  }, [descriptor, auth]);

  function revalidateAction(action: () => void): void {
    if (auth.scope === "public") { action(); return; }
    if (checkingAction.current) return;
    checkingAction.current = true;
    const attached = guard.current;
    void attached?.revalidate().then((valid) => {
      checkingAction.current = false;
      if (valid && guard.current === attached) action();
    });
  }

  if (state.kind === "ready") return <ReplayScreen key={descriptor.artifact_hash} data={state.data} onAction={revalidateAction} />;
  if (state.kind === "error") return (
    <section className="rounded-card border border-line bg-surface p-6">
      <h2 className="text-lg font-medium text-ink">{state.tooLarge ? "Replay exceeds browser limits" : "Replay could not be loaded"}</h2>
      <p role="alert" className="mt-3 max-w-prose text-sm leading-6 text-muted">{state.message}</p>
      <div className="mt-4 flex flex-wrap gap-3">{state.tooLarge ? null : <button type="button" onClick={onRetry} className="min-h-11 rounded-input bg-accent px-4 text-sm font-semibold text-accent-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">Retry loading</button>}<Link href="/runs" className="inline-flex min-h-11 items-center rounded-input border border-line-strong px-4 text-sm text-ink">Back to runs</Link></div>
    </section>
  );
  return (
    <section aria-busy="true" aria-label="Loading recorded replay" className="space-y-4 rounded-card border border-line bg-surface p-4">
      <p role="status" className="text-sm text-muted">Loading recorded frames: {state.loaded.toLocaleString("en-GB")} of {descriptor.frame_count.toLocaleString("en-GB")}. Playback starts paused after the first verified candles.</p>
      <div aria-hidden="true" className="h-80 rounded-panel bg-surface-2" />
      <div aria-hidden="true" className="grid grid-cols-2 gap-3 sm:grid-cols-4">{[0, 1, 2, 3].map((key) => <div key={key} className="h-20 rounded-panel bg-surface-2" />)}</div>
    </section>
  );
}
