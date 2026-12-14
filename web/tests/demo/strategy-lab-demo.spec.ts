import { test } from "../e2e/support/fixtures";
import { productJourney } from "../e2e/support/journey";

test("record the real-data strategy lab journey without substituting unavailable history", async ({ page, audit }) => {
  // #given an isolated live-mode application with only existing market evidence
  // #when a visitor configures and runs their strategy through the product UI
  // #then reached stages have evidence; unmet dependencies are explicitly blocked
  await productJourney(page, audit);
});
