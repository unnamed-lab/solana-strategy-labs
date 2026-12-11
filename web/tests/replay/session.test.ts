import { readFileSync } from "node:fs";
import path from "node:path";

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ReplayDescriptorSchema } from "@/lib/contract/replay";
import { createReplaySessionGuard, REPLAY_SESSION_POLL_MS, REPLAY_SESSION_TIMEOUT_MS, type ReplayAuthContext, type ReplaySessionHost } from "@/lib/replay/load";

const descriptor = ReplayDescriptorSchema.parse(JSON.parse(readFileSync(path.join(process.cwd(), "fixtures/replay/v1/run-replay-spot/descriptor.json"), "utf8")));
const instant = 1_800_000_000_000;
const auth: ReplayAuthContext = { scope: "private", binding: "a".repeat(64), expiresAt: instant / 1000 + 600 };

function response(changes: Record<string, string> = {}): Response {
  return new Response(null, { headers: {
    "x-replay-access": "private", "x-replay-auth": auth.binding!,
    "x-replay-session-expires-at": String(auth.expiresAt), "x-replay-artifact": descriptor.artifact_hash!, ...changes,
  } });
}

function harness(context: ReplayAuthContext = auth, clock: Pick<ReplaySessionHost, "setTimer"> = {
  setTimer: (callback, delay) => setTimeout(callback, delay),
}) {
  let active = true;
  let listener: ((event: "suspend" | "resume" | "change") => void) | null = null;
  const unsubscribe = vi.fn();
  const host: ReplaySessionHost = {
    isActive: () => active, now: Date.now,
    setTimer: clock.setTimer, clearTimer: clearTimeout,
    subscribe: (next) => { listener = next; return unsubscribe; },
  };
  let framesRetained = false;
  let schedulerMounted = false;
  const callbacks = {
    validated: vi.fn(() => { framesRetained = true; schedulerMounted = true; }),
    suspend: vi.fn(() => { framesRetained = false; schedulerMounted = false; }),
    failed: vi.fn(() => { framesRetained = false; schedulerMounted = false; }),
  };
  const guard = createReplaySessionGuard(descriptor, context, host, callbacks);
  return { guard, callbacks, unsubscribe,
    retained: () => ({ framesRetained, schedulerMounted }),
    event: (event: "suspend" | "resume" | "change", isActive = true) => { active = isActive; listener?.(event); },
  };
}

beforeEach(() => { vi.useFakeTimers(); vi.setSystemTime(instant); });
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

describe("private replay session lifecycle", () => {
  it("validates via a same-origin uncached descriptor before exposing frames", async () => {
    // #given a private session-bound route with no loaded data
    let complete: ((value: Response) => void) | undefined;
    const request = vi.fn<typeof fetch>().mockReturnValue(new Promise((resolve) => { complete = resolve; }));
    vi.stubGlobal("fetch", request);
    const test = harness();
    // #when the backend authorisation is outstanding
    expect(test.retained()).toEqual({ framesRetained: false, schedulerMounted: false });
    complete?.(response());
    await vi.advanceTimersByTimeAsync(0);
    // #then only verified data can mount and the cookie is never sent in browser headers
    expect(request.mock.calls[0]).toMatchObject([`/api/runs/${descriptor.run_id}/replay/v1`, {
      method: "HEAD", cache: "no-store", credentials: "same-origin", redirect: "error",
      headers: { "x-replay-auth": auth.binding, "x-replay-artifact": descriptor.artifact_hash },
    }]);
    expect(test.retained()).toEqual({ framesRetained: true, schedulerMounted: true });
    test.guard.dispose();
  });

  it.each([401, 403, 404, 409, 429, 503])("clears frames and detaches playback when periodic validation returns %s", async (status) => {
    // #given a previously authorised loaded replay
    const request = vi.fn<typeof fetch>().mockResolvedValueOnce(response()).mockResolvedValueOnce(new Response(null, { status }));
    vi.stubGlobal("fetch", request);
    const test = harness();
    await vi.advanceTimersByTimeAsync(0);
    // #when an unchanged cookie was revoked, expired or can no longer be checked
    await vi.advanceTimersByTimeAsync(REPLAY_SESSION_POLL_MS);
    // #then no previously loaded frame or running scheduler survives
    expect({ ...test.retained(), failures: test.callbacks.failed.mock.calls.length }).toEqual({ framesRetained: false, schedulerMounted: false, failures: 1 });
    test.guard.dispose();
  });

  it.each(["x-replay-auth", "x-replay-access", "x-replay-artifact", "x-replay-session-expires-at"])("fails closed on changed %s even when the descriptor returns 200", async (header) => {
    // #given a healthy backend response for another session or artifact
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(response({ [header]: "changed" })));
    const test = harness();
    // #when the original binding is revalidated
    await vi.advanceTimersByTimeAsync(0);
    // #then status 200 alone does not retain access
    expect(test.callbacks.failed).toHaveBeenCalledOnce();
    expect(test.callbacks.validated).not.toHaveBeenCalled();
    test.guard.dispose();
  });

  it("clears immediately at the known expiry instead of waiting for a poll", async () => {
    // #given a session that expires between two polling deadlines
    const expiring = { ...auth, expiresAt: instant / 1000 + 2 } as const;
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(response({ "x-replay-session-expires-at": String(expiring.expiresAt) })));
    const test = harness(expiring);
    await vi.advanceTimersByTimeAsync(0);
    // #when its expiry is reached
    await vi.advanceTimersByTimeAsync(2000);
    // #then all loaded data is gone even without a browser event or another response
    expect({ ...test.retained(), failures: test.callbacks.failed.mock.calls.length }).toEqual({ framesRetained: false, schedulerMounted: false, failures: 1 });
    test.guard.dispose();
  });

  it.each([2_147_483_647, 2_147_483_648, 30 * 24 * 60 * 60 * 1000])("retains a valid long session with %s ms remaining without overflowing browser timers", async (remaining) => {
    // #given a browser that overflows oversized delays to one millisecond
    const context = { ...auth, expiresAt: (instant + remaining) / 1000 } as const;
    const setTimer = vi.fn<ReplaySessionHost["setTimer"]>((callback, delay) => setTimeout(callback, delay > 2_147_483_647 ? 1 : delay));
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(response({ "x-replay-session-expires-at": String(context.expiresAt) })));
    const test = harness(context, { setTimer });
    // #when the initial access check and several polls finish
    await vi.advanceTimersByTimeAsync(REPLAY_SESSION_POLL_MS * 2);
    // #then every timer fits the browser limit and verified frames remain available
    expect({ bounded: setTimer.mock.calls.every(([, delay]) => delay <= 2_147_483_647), ...test.retained(), failures: test.callbacks.failed.mock.calls.length })
      .toEqual({ bounded: true, framesRetained: true, schedulerMounted: true, failures: 0 });
    test.guard.dispose();
  });

  it("rearms a 30-day expiry and clears exactly at its deadline while hidden", async () => {
    // #given a long-lived private session with its polling suspended in a hidden tab
    const duration = 30 * 24 * 60 * 60 * 1000;
    const context = { ...auth, expiresAt: (instant + duration) / 1000 } as const;
    const setTimer = vi.fn<ReplaySessionHost["setTimer"]>((callback, delay) => setTimeout(callback, delay > 2_147_483_647 ? 1 : delay));
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(response({ "x-replay-session-expires-at": String(context.expiresAt) })));
    const test = harness(context, { setTimer });
    await vi.advanceTimersByTimeAsync(0);
    test.event("suspend", false);
    // #when the maximum timer elapses before the real expiry
    await vi.advanceTimersByTimeAsync(2_147_483_647);
    const failuresAtRearm = test.callbacks.failed.mock.calls.length;
    const rearmedDelay = setTimer.mock.calls.at(-1)?.[1];
    await vi.advanceTimersByTimeAsync(duration - 2_147_483_647 - 1);
    const failuresBeforeExpiry = test.callbacks.failed.mock.calls.length;
    await vi.advanceTimersByTimeAsync(1);
    // #then rearming never revokes early but the true expiry still fails closed once
    expect({ failuresAtRearm, rearmedDelay, failuresBeforeExpiry, failuresAtExpiry: test.callbacks.failed.mock.calls.length })
      .toEqual({ failuresAtRearm: 0, rearmedDelay: duration - 2_147_483_647, failuresBeforeExpiry: 0, failuresAtExpiry: 1 });
    test.guard.dispose();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("clears on hide and requires a new authorisation before a visible resume", async () => {
    // #given a loaded private replay
    const request = vi.fn<typeof fetch>().mockResolvedValueOnce(response()).mockResolvedValueOnce(new Response(null, { status: 404 }));
    vi.stubGlobal("fetch", request);
    const test = harness();
    await vi.advanceTimersByTimeAsync(0);
    // #when the tab hides and returns after logout in another tab
    test.event("suspend", false);
    expect(test.retained()).toEqual({ framesRetained: false, schedulerMounted: false });
    test.event("resume");
    await vi.advanceTimersByTimeAsync(0);
    // #then no old frame is restored by the focus or visibility event
    expect({ mounts: test.callbacks.validated.mock.calls.length, ...test.retained() }).toEqual({ mounts: 1, framesRetained: false, schedulerMounted: false });
    test.guard.dispose();
  });

  it("clears on cross-tab auth hints before revalidating a changed wallet", async () => {
    // #given an already loaded owner session
    let complete: ((value: Response) => void) | undefined;
    const request = vi.fn<typeof fetch>().mockResolvedValueOnce(response()).mockReturnValueOnce(new Promise((resolve) => { complete = resolve; }));
    vi.stubGlobal("fetch", request);
    const test = harness();
    await vi.advanceTimersByTimeAsync(0);
    // #when a storage or BroadcastChannel hint arrives
    test.event("change");
    expect(test.retained()).toEqual({ framesRetained: false, schedulerMounted: false });
    complete?.(response({ "x-replay-auth": "b".repeat(64) }));
    await vi.advanceTimersByTimeAsync(0);
    // #then the replacement session cannot revive the original private data
    expect(test.callbacks.failed).toHaveBeenCalledOnce();
    test.guard.dispose();
  });

  it("checks again on every requested playback resume", async () => {
    // #given an initially authorised paused replay
    const request = vi.fn<typeof fetch>().mockResolvedValueOnce(response()).mockResolvedValueOnce(new Response(null, { status: 404 }));
    vi.stubGlobal("fetch", request);
    const test = harness();
    await vi.advanceTimersByTimeAsync(0);
    // #when a resume is attempted before the next poll but after revocation
    const allowed = await test.guard.revalidate();
    // #then the original success is never treated as an authorisation cache
    expect({ allowed, requests: request.mock.calls.length, ...test.retained() }).toEqual({ allowed: false, requests: 2, framesRetained: false, schedulerMounted: false });
    test.guard.dispose();
  });

  it("times out and clears when revalidation never responds", async () => {
    // #given loaded data whose next descriptor read hangs
    const request = vi.fn<typeof fetch>().mockResolvedValueOnce(response()).mockImplementationOnce(() => new Promise(() => undefined));
    vi.stubGlobal("fetch", request);
    const test = harness();
    await vi.advanceTimersByTimeAsync(0);
    // #when the 15 second polling interval plus 5 second response deadline passes
    await vi.advanceTimersByTimeAsync(REPLAY_SESSION_POLL_MS + REPLAY_SESSION_TIMEOUT_MS);
    // #then uncertainty does not leave old evidence playable
    expect(test.retained()).toEqual({ framesRetained: false, schedulerMounted: false });
    expect(test.callbacks.failed).toHaveBeenCalledOnce();
    test.guard.dispose();
  });

  it.each(["hide", "dispose"])("does not mount from a late response after %s", async (action) => {
    // #given an authorisation request whose transport ignores cancellation
    let complete: ((value: Response) => void) | undefined;
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockReturnValue(new Promise((resolve) => { complete = resolve; })));
    const test = harness();
    // #when the load generation is abandoned before that response arrives
    if (action === "hide") test.event("suspend", false);
    else test.guard.dispose();
    complete?.(response());
    await vi.advanceTimersByTimeAsync(0);
    // #then a stale 200 response cannot resurrect the scheduler or arrays
    expect(test.callbacks.validated).not.toHaveBeenCalled();
    test.guard.dispose();
  });

  it("disposes timers and subscriptions even when the transport ignores cancellation", async () => {
    // #given an authorisation request that never completes on its own
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockImplementation(() => new Promise(() => undefined)));
    const test = harness();
    // #when the route is unmounted
    test.guard.dispose();
    await vi.advanceTimersByTimeAsync(0);
    // #then no watchdog, poll or expiry timer remains attached to the old route
    expect({ timers: vi.getTimerCount(), unsubscribed: test.unsubscribe.mock.calls.length, failures: test.callbacks.failed.mock.calls.length })
      .toEqual({ timers: 0, unsubscribed: 1, failures: 0 });
  });

  it("keeps explicitly public demos anonymous with no private polling or event subscription", async () => {
    // #given a descriptor the server classified as explicitly public
    const request = vi.fn<typeof fetch>();
    vi.stubGlobal("fetch", request);
    const test = harness({ scope: "public", binding: null, expiresAt: null });
    // #when an anonymous visitor opens it and time passes
    await vi.advanceTimersByTimeAsync(REPLAY_SESSION_POLL_MS * 2);
    // #then no session is invented and the public replay remains usable
    expect({ requests: request.mock.calls.length, ...test.retained() }).toEqual({ requests: 0, framesRetained: true, schedulerMounted: true });
    test.guard.dispose();
    expect(test.unsubscribe).not.toHaveBeenCalled();
  });
});
