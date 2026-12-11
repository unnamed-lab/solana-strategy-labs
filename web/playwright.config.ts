import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "playwright/test";

const mode = process.env.E2E_MODE ?? "audit";
const output = process.env.E2E_OUTPUT;
if (!output) throw new Error("Run via pnpm test:e2e, test:e2e:demo or test:e2e:diagnostic");
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const webPort = Number(process.env.E2E_WEB_PORT ?? 3105);
const apiPort = Number(process.env.E2E_API_PORT ?? 8105);
const production = process.env.E2E_SERVER_MODE === "production";
const baseURL = process.env.E2E_BASE_URL ?? `http://localhost:${webPort}`;
const url = new URL(baseURL);
if (!/^https?:$/.test(url.protocol) || url.username || url.password || url.search || url.hash) {
  throw new Error("E2E_BASE_URL must be an HTTP(S) origin without credentials or queries");
}
const python = path.join(root, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");

export default defineConfig({
  testDir: "./tests",
  testMatch: mode === "demo" ? "demo/**/*.spec.ts" : "e2e/audit/**/*.spec.ts",
  outputDir: path.join(output, "tests"),
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: mode === "demo" ? 300_000 : 180_000,
  expect: { timeout: 15_000 },
  forbidOnly: !!process.env.CI,
  reporter: [["list"], ["./tests/e2e/support/reporter.ts"], ["html", { outputFolder: path.join(output, "html"), open: "never" }]],
  use: {
    baseURL, browserName: "chromium", locale: "en-GB", timezoneId: "UTC",
    ...(process.env.E2E_CHANNEL ? { channel: process.env.E2E_CHANNEL } : {}),
    viewport: { width: 1440, height: 900 }, colorScheme: "dark", reducedMotion: "reduce",
    actionTimeout: 30_000, navigationTimeout: 120_000,
    screenshot: "only-on-failure", video: mode === "demo" ? "on" : "retain-on-failure",
    // Raw traces contain cookies. The shared fixture records and scrubs before attaching.
    trace: "off", serviceWorkers: "block",
  },
  webServer: process.env.E2E_BASE_URL ? [] : [
    {
      command: `"${python}" "${path.join(root, "scripts/e2e-sandbox.py")}" serve --db "${process.env.E2E_DB}" --port ${apiPort}`,
      cwd: root, url: `http://127.0.0.1:${apiPort}/api/health`, reuseExistingServer: false,
      timeout: 60_000, stdout: "ignore", stderr: "pipe",
      env: { PYTHONPATH: path.join(root, "backend/src"), DB_PATH: process.env.E2E_DB!, WEB_ORIGIN: baseURL,
        COINGECKO_API_KEY: "", TWELVEDATA_API_KEY: "", SESSION_SECRET: "", SIWS_DOMAIN: url.host },
    },
    {
      command: `node node_modules/next/dist/bin/next ${production ? "start" : "dev"} --hostname localhost --port ${webPort}`,
      url: `${baseURL}/icon.svg`, reuseExistingServer: false, timeout: 180_000, stdout: "ignore", stderr: "pipe",
      env: { API_MODE: "live", API_BASE_URL: `http://127.0.0.1:${apiPort}`, PORT: String(webPort), NEXT_DIST_DIR: production ? ".next-e2e/production" : `.next-e2e/${webPort}`, NEXT_TELEMETRY_DISABLED: "1" },
    },
  ],
});
