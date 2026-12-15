import { expect, test } from "../support/fixtures";

test("marketing prose renders in the loaded Onest variable family", async ({ page }) => {
  // #given the actual homepage with its self-hosted font resources settled
  await page.goto("/");
  await page.evaluate(() => document.fonts.ready.then(() => undefined));

  // #when the headline's resolved family and variable face are inspected
  const typography = await page.locator("h1").evaluate((element) => {
    const family = getComputedStyle(element).fontFamily;
    const faces = Array.from(document.fonts).filter((face) => /onest/i.test(face.family));
    return { family, variableLoaded: faces.some((face) => face.weight === "100 900" && face.status === "loaded") };
  });

  // #then prose uses Onest, not the previous face or a silent fallback
  expect({ onest: /onest/i.test(typography.family), variableLoaded: typography.variableLoaded }).toEqual({ onest: true, variableLoaded: true });
});

test("recorded financial metrics render in loaded Geist with tabular numerals", async ({ page }) => {
  // #given the labelled synthetic preview, not a live market result
  await page.goto("/");
  await page.evaluate(() => document.fonts.ready.then(() => undefined));

  // #when the recorded equity figure's data typography is inspected
  const typography = await page.locator(".m-hero .m-preview-metric dd").first().evaluate((element) => {
    const style = getComputedStyle(element);
    const faces = Array.from(document.fonts).filter((face) => /geist/i.test(face.family) && !/mono/i.test(face.family));
    return { family: style.fontFamily, numerals: style.fontVariantNumeric, variableLoaded: faces.some((face) => face.weight === "100 900" && face.status === "loaded") };
  });

  // #then financial data has its own aligned sans-serif role
  expect({ geist: /geist/i.test(typography.family), numerals: typography.numerals, variableLoaded: typography.variableLoaded }).toEqual({ geist: true, numerals: "tabular-nums", variableLoaded: true });
});
