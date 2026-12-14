import { test, expect } from "../support/fixtures";
import { navigate } from "../support/journey";

test("marketing homepage leads into the app and workspace history remains intact", async ({ page, audit }) => {
  // #given the public marketing homepage is the new root route
  await page.goto("/");
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("heading", { name: "Test your strategy before you risk capital.", exact: true })).toBeVisible();
  await expect(page.getByText("Illustrative · synthetic spot · 15m", { exact: true })).toBeVisible();
  // #when following the explicit app entry CTA
  await page.locator(".m-hero").getByRole("link", { name: "Open Strategy Lab", exact: true }).click();
  await expect(page).toHaveURL(/\/lab$/);
  // #when following real navigation controls
  for (const [name, route] of [["Strategies", "/strategies"], ["Runs", "/runs"], ["Reports", "/reports"], ["Settings", "/settings"], ["Lab", "/lab"]]) {
    await audit.stage(`navigate-${name}`, async () => { await navigate(page, name!, route!); await audit.noFatalBoundary(); });
  }
  await page.goBack();
  await expect(page).toHaveURL(/\/settings$/);
  await page.goForward();
  // #then history restores the intended workspace page
  await expect(page).toHaveURL(/\/lab$/);
});

test("mobile Lab exposes research controls without document overflow", async ({ page, audit }) => {
  // #given a 390px viewport
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/lab");
  await expect(page.getByRole("heading", { name: "Select a market", exact: true })).toBeVisible();
  // #when inspecting real rendered geometry
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  await audit.shot("lab-mobile");
  // #then the document fits the mobile viewport
  expect(overflow).toBeLessThanOrEqual(1);
});
