import { describe, expect, it } from "vitest";

import { WalletServiceError, walletFailureMessage } from "@/lib/auth/wallet";

describe("#given a wallet sign-in failure, #when the message is derived, #then the cause stays distinct", () => {
  it("reports a rejected signature request as a wallet decision, not a service outage", () => {
    const rejected = Object.assign(new Error("User rejected the request."), { code: 4001 });
    expect(walletFailureMessage(rejected)).toContain("rejected");
    expect(walletFailureMessage(rejected).toLowerCase()).not.toContain("account service");
  });

  it("reports account-service failures as retryable service problems", () => {
    expect(walletFailureMessage(new WalletServiceError())).toContain("account service");
  });

  it("reports an unexpected message refusal without claiming success", () => {
    expect(walletFailureMessage(new Error("Unexpected sign-in message"))).toContain("was not confirmed");
  });
});
