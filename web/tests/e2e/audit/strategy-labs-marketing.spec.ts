import { expect, test } from "../support/fixtures";

test("Strategy Labs homepage exposes the simulation research workflow and real actions", async ({ page, audit }) => {
  // #given the public homepage and current guest-access research workflow
  await page.goto("/");

  // #when a first-time visitor scans its primary message and workflow
  await expect(page.getByRole("heading", { name: "Test your strategy before you risk capital." })).toBeVisible();
  await expect(page.getByText("Simulation only. No live orders.", { exact: true })).toBeVisible();
  await expect(page.locator("#workflow").getByRole("listitem")).toHaveCount(6);
  await expect(page.locator("#workflow").getByText("Available", { exact: true })).toHaveCount(4);
  await expect(page.locator("#workflow").getByText("In development", { exact: true })).toHaveCount(1);
  await expect(page.locator("#workflow").getByText("Planned", { exact: true })).toHaveCount(1);

  // #then the main buttons point to the currently supported research and replay routes
  const intro = page.locator(".m-hero");
  await expect(intro.getByRole("link", { name: "Open Strategy Lab", exact: true })).toHaveAttribute("href", "/lab");
  await expect(intro.getByRole("link", { name: "Explore Historical Replay", exact: true })).toHaveAttribute("href", "/historical-replay");
  await audit.noFatalBoundary();
});

test("roadmap distinguishes current research from future trading features", async ({ page, audit }) => {
  // #given the roadmap is reachable from the site's primary navigation
  await page.goto("/");
  await page.getByRole("navigation", { name: "Marketing", exact: true }).getByRole("link", { name: "Roadmap" }).click();

  // #when visitors inspect the roadmap
  await expect(page).toHaveURL(/\/roadmap$/);
  await expect(page.getByRole("heading", { name: "From historical testing to live markets." })).toBeVisible();
  for (const status of ["Available", "In development", "Planned"]) {
    await expect(page.getByRole("heading", { name: status, exact: true })).toBeVisible();
  }

  // #then planned-only ideas are disclosed, with no false live-order CTA
  await expect(page.getByRole("heading", { name: "One workspace. Multiple trading accounts." })).toBeVisible();
  await expect(page.getByText("No live orders are placed", { exact: false })).toBeVisible();
  await expect(page.getByRole("link", { name: /place (a )?live order/i })).toHaveCount(0);
  await expect(page.locator(".m-page-hero").getByRole("link", { name: "Open Strategy Lab", exact: true })).toHaveAttribute("href", "/lab");
  await audit.noFatalBoundary();
});

test("homepage gives its editorial headline space without overlapping the preview", async ({ page }) => {
  // #given a desktop visitor with motion disabled and the chart ready
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.evaluate(() => document.fonts.ready.then(() => undefined));
  const preview = page.locator(".m-hero [data-testid='product-preview']");
  await expect(preview.locator("canvas").first()).toBeVisible();

  // #when the owner-requested display size and the following preview are measured
  const typography = await page.locator("h1").evaluate((element) => {
    const style = getComputedStyle(element);
    return { size: parseFloat(style.fontSize), bottom: element.getBoundingClientRect().bottom };
  });
  const bounds = await preview.boundingBox();

  // #then the larger display retains all four recorded metrics rather than cropping them
  expect({
    editorialScale: typography.size >= 76 && typography.size <= 96,
    separated: (bounds?.y ?? 0) > typography.bottom,
    metrics: await preview.locator(".m-preview-metric dd:visible").count(),
    previewInView: bounds !== null && bounds.y + bounds.height <= 900,
  }).toEqual({ editorialScale: true, separated: true, metrics: 4, previewInView: true });
});

test("narrow screens keep decision evidence and comparison text inside the page gutters", async ({ page }) => {
  // #given a narrow viewport with the loaded chart and text
  await page.setViewportSize({ width: 320, height: 700 });
  await page.goto("/");
  await expect(page.locator(".m-hero canvas").first()).toBeVisible();
  await page.evaluate(() => document.fonts.ready.then(() => undefined));

  // #when a reader compares the preview with the research workflow
  const readout = page.locator(".m-hero").getByRole("complementary", { name: "Recorded decision evidence" });
  const spill = await page.locator("#comparison .m-wrap").evaluate((el) => el.scrollWidth - el.clientWidth);

  // #then risk context remains accessible and the table fits its content width
  expect({ visible: await readout.isVisible(), spill }).toEqual({ visible: true, spill: 0 });
});

test("roadmap introduction does not compete with the next heading on desktop", async ({ page }) => {
  // #given the desktop roadmap with its introductory CTAs
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/roadmap");
  await page.evaluate(() => document.fonts.ready.then(() => undefined));

  // #when the next section's heading is measured in the initial view
  const bounds = await page.locator("#roadmap-status h2").first().boundingBox();

  // #then the initial viewport remains focused on the roadmap introduction
  expect(bounds?.y ?? -Infinity).toBeGreaterThanOrEqual(900);
});
