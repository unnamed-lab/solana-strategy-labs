import { describe, expect, it } from "vitest";

import { labGateState } from "@/lib/auth/wallet";
import type { Access } from "@/lib/contract/api";

const BASE: Access = {
  tier: "guest",
  address: null,
  daily: 0,
  used: 0,
  max_candles: 6000,
  sample: null,
  judge_gate: false,
  judge_active: false,
  basic_active: false,
  x_handle: "unnamedcodes",
  restricted: false,
  sign_in_required: false,
};

const ADDRESS = "11111111111111111111111111111112";

describe("#given access states, #when the Lab gate is evaluated, #then wallet and basic claim are required before entry", () => {
  it("stays loading while access is unknown", () => {
    expect(labGateState(null)).toBe("loading");
  });

  it("opens for guests on deployments that do not require sign-in", () => {
    expect(labGateState(BASE)).toBe("open");
  });

  it("asks for a wallet connection when sign-in is required", () => {
    expect(labGateState({ ...BASE, sign_in_required: true })).toBe("connect");
  });

  it("asks a signed-in free account on a restricted deployment to claim basic access first", () => {
    expect(labGateState({ ...BASE, tier: "free", address: ADDRESS, daily: 3, restricted: true })).toBe("claim");
  });

  it("opens for a signed-in free account on an open deployment", () => {
    expect(labGateState({ ...BASE, tier: "free", address: ADDRESS, daily: 3 })).toBe("open");
  });

  it("opens for a basic account", () => {
    expect(labGateState({ ...BASE, tier: "basic", address: ADDRESS, basic_active: true })).toBe("open");
  });

  it("opens for judge access without a wallet address", () => {
    expect(labGateState({ ...BASE, tier: "judge", judge_active: true })).toBe("open");
  });
});
