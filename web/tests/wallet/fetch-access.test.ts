import { afterEach, describe, expect, it, vi } from "vitest";

import { fetchAccess } from "@/lib/auth/wallet";

const ACCESS = {
  tier: "guest",
  address: null,
  daily: 10,
  used: 0,
  max_candles: 1000,
  sample: null,
};

describe("#given concurrent access checks from the shell and the Lab, #when fetchAccess is called twice at once, #then one request serves both", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("shares the in-flight request and re-reads after it settles", async () => {
    let release: (value: unknown) => void = () => undefined;
    const gate = new Promise<unknown>((resolve) => {
      release = resolve;
    });
    const fetchMock = vi.fn((_input: unknown) =>
      gate.then(() => ({ ok: true, json: async () => ACCESS })),
    );
    vi.stubGlobal("fetch", fetchMock);

    const first = fetchAccess();
    const second = fetchAccess();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/auth/access");

    release(undefined);
    await expect(first).resolves.toMatchObject({ tier: "guest" });
    await expect(second).resolves.toMatchObject({ tier: "guest" });

    await fetchAccess();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});
