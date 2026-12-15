import { spawnSync } from "node:child_process";
import { mkdirSync, writeFileSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { randomUUID } from "node:crypto";

const web = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const root = path.dirname(web);
const mode = process.argv[2] ?? "audit";
if (!["audit", "demo", "diagnostic", "report"].includes(mode)) throw new Error("Unknown E2E profile");
const cache = path.join(root, ".cache", "playwright");
if (mode === "report") {
  const latest = JSON.parse(readFileSync(path.join(cache, "latest.json"), "utf8"));
  const result = spawnSync(process.execPath, [path.join(web, "node_modules/playwright/cli.js"), "show-report", path.join(latest.output, "html")], { stdio: "inherit" });
  process.exit(result.status ?? 1);
}
const output = path.join(cache, `${new Date().toISOString().replaceAll(/[:.]/g, "-")}-${mode}-${randomUUID().slice(0, 8)}`);
mkdirSync(output, { recursive: true });
const python = path.join(root, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
const env = { ...process.env, PYTHONPATH: path.join(root, "backend/src"), E2E_OUTPUT: output, E2E_MODE: mode };
for (const key of Object.keys(env)) {
  if (/key|secret|password|token|cookie|authorization/i.test(key)) delete env[key];
}
if (env.E2E_BASE_URL && env.E2E_ALLOW_WRITES !== "1") {
  throw new Error("External URL tests create labelled guest drafts and runs. Set E2E_ALLOW_WRITES=1 only for an authorised test deployment.");
}
if (!env.E2E_BASE_URL) {
  delete env.DATABASE_URL;
  env.PUBLIC_ACCESS = "false";
  env.SITE_URL = `http://localhost:${env.E2E_WEB_PORT ?? 3105}`;
  env.E2E_DB = path.join(output, "sandbox.sqlite");
  const source = env.E2E_SOURCE_DB ?? path.join(root, "data/strategy-lab.sqlite");
  const setup = spawnSync(python, [path.join(root, "scripts/e2e-sandbox.py"), "prepare", "--db", env.E2E_DB, "--source", source], { cwd: root, env, stdio: "inherit", timeout: 120_000 });
  if (setup.status !== 0) process.exit(setup.status ?? 1);
}
writeFileSync(path.join(cache, "latest.json"), JSON.stringify({ output, mode }));
writeFileSync(path.join(output, "environment.json"), JSON.stringify({ mode, isolation: !env.E2E_BASE_URL, channel: env.E2E_CHANNEL ?? "bundled-chromium", baseURL: env.E2E_BASE_URL ?? `http://localhost:${env.E2E_WEB_PORT ?? 3105}`, viewport: "1440x900", locale: "en-GB", timezone: "UTC", source: "Existing cache evidence only; no provider imports or synthetic promotion" }, null, 2));
process.stdout.write(`Evidence: ${output}\n`);
const result = spawnSync(process.execPath, [path.join(web, "node_modules/playwright/cli.js"), "test", "--config", "playwright.config.ts", ...process.argv.slice(3)], { cwd: web, env, stdio: "inherit" });
process.exit(result.status ?? 1);
