import { describe, expect, it } from "vitest";

import { DEMO_SCENARIOS } from "@/lib/marketing/demo";
import { getMarketingDemo } from "@/lib/marketing/demo-server";

describe("marketing replay scenarios", () => {
  it("labels the recorded stop-loss outcome as a loss", async () => {
    // #given the recorded spot fixture closes its first trade at the initial stop
    const demo = await getMarketingDemo();
    const trade = demo.traces.spot.trades.find((item) => item.exit_reason === "stopLoss" && item.exit_index === 64);

    // #when the public replay offers that event
    const scenario = DEMO_SCENARIOS.find((item) => item.id === "stop-loss");

    // #then the label and the exact stored outcome describe the same event
    expect({ label: scenario?.label, pnl: trade?.pnl_usd, reason: trade?.exit_reason }).toEqual({
      label: "Stop-loss hit · loss",
      pnl: -218.47884095756382,
      reason: "stopLoss",
    });
  });

  it("offers a distinct recorded trailing stop that exits with profit protected", async () => {
    // #given the margin replay records a raised trailing stop and its real engine fill
    const demo = await getMarketingDemo();
    const trade = demo.traces.margin.trades.find((item) => item.exit_index === 102);
    const scenario = DEMO_SCENARIOS.find((item) => item.id === "trailing-stop");

    // #when the public replay presents the separately labelled gain scenario
    // #then its recorded trailing level is above entry and its net PnL is positive
    expect({
      label: scenario?.label,
      mode: demo.traces.margin.mode,
      leverage: demo.traces.margin.maxLeverage,
      reason: trade?.exit_reason,
      entryBelowStop: trade === undefined ? false : (trade.stop_price ?? 0) > trade.entry_price,
      pnl: trade?.pnl_usd,
    }).toEqual({
      label: "Trailing stop · profit protected",
      mode: "synthetic margin",
      leverage: 3,
      reason: "trailingStop",
      entryBelowStop: true,
      pnl: 3045.0758744919685,
    });
  });
});
