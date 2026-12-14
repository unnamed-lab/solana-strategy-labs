import { test } from "../support/fixtures";
import { productJourney } from "../support/journey";

test("real backtest, frozen ledger and report export agree and persist", async ({ page, audit }) => {
  // #given real cached source evidence and fresh guest ownership
  // #when executing the same user-driven path as the presentation
  // #then configuration, ledger costs and report export must agree
  await productJourney(page, audit);
});
