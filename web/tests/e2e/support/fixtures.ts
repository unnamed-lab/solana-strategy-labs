import { spawnSync } from "node:child_process";
import { unlink, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { test as base, expect, type Page, type TestInfo, type Request } from "playwright/test";

import { redact, safeUrl } from "./redact";

interface Event {
  kind: string; step: string; route: string; ms: number;
  url?: string; method?: string; status?: number; message?: string; category?: string; expected?: boolean;
}
interface Stage { id: string; status: "passed" | "blocked" | "failed"; route: string; detail?: string }

export class Audit {
  readonly events: Event[] = [];
  readonly stages: Stage[] = [];
  private step = "setup";
  private readonly started = Date.now();
  private readonly allowed: { path: string; status: number }[] = [];
  private readonly requests = new WeakMap<Request, { step: string; route: string }>();

  constructor(readonly page: Page, readonly info: TestInfo) {
    page.on("console", (message) => { if (message.type() === "error") this.record("console-error", { message: redact(message.text()) }); });
    page.on("pageerror", (error) => this.record("page-exception", { message: redact(error.message) }));
    page.on("request", (request) => this.requests.set(request, { step: this.step, route: this.route() }));
    page.on("response", (response) => {
      if (response.status() < 400) return;
      const request = response.request();
      const pathname = new URL(request.url()).pathname;
      this.record("http-error", { ...this.requests.get(request), url: safeUrl(request.url()), method: request.method(), status: response.status(),
        category: this.category(request, response.status()), expected: this.allowed.some((item) => item.path === pathname && item.status === response.status()) });
    });
    page.on("requestfailed", (request) => this.record("request-failed", {
      ...this.requests.get(request), url: safeUrl(request.url()), method: request.method(), message: redact(request.failure()?.errorText ?? "unknown"),
      category: request.failure()?.errorText.includes("ABORTED") ? "navigation-or-search-cancellation" : this.category(request),
    }));
    page.on("requestfinished", (request) => {
      if (request.resourceType() !== "document" && !new URL(request.url()).pathname.startsWith("/api/")) return;
      const timing = request.timing();
      this.record("request-timing", { ...this.requests.get(request), url: safeUrl(request.url()), method: request.method(), ms: Math.round(timing.responseEnd) });
    });
    page.on("framenavigated", (frame) => { if (frame === page.mainFrame()) this.record("navigation", { url: safeUrl(frame.url()) }); });
  }

  private category(request: Request, status?: number): string {
    const url = new URL(request.url());
    if (url.origin !== new URL(this.info.project.use.baseURL!).origin) return "external-resource";
    if (status === 401 || status === 403) return "authentication-or-permission";
    if (/dataset|candles|research\/pools/.test(url.pathname)) return "historical-data";
    if (url.pathname.startsWith("/api/")) return "application-api";
    return request.isNavigationRequest() ? "navigation" : "static-asset";
  }

  private route(): string { try { return new URL(this.page.url()).pathname; } catch { return "about:blank"; } }
  private record(kind: string, data: Partial<Event> = {}): void {
    if (this.events.length < 5000) this.events.push({ kind, step: this.step, route: this.route(), ms: Date.now() - this.started, ...data });
  }
  expectHttp(pathname: string, status: number): void { this.allowed.push({ path: pathname, status }); }

  async stage<T>(id: string, action: () => Promise<T>): Promise<T> {
    this.step = id;
    return base.step(id, async () => {
      try {
        const blockedBefore = this.stages.filter((stage) => stage.status === "blocked").length;
        const result = await action();
        this.stages.push({ id, status: this.stages.filter((stage) => stage.status === "blocked").length > blockedBefore ? "blocked" : "passed", route: this.route() });
        return result;
      } catch (error) {
        const detail = redact(error instanceof Error ? error.message : String(error));
        this.stages.push({ id, status: "failed", route: this.route(), detail });
        this.record("assertion-or-action-failure", { message: detail });
        throw error;
      }
    });
  }

  block(id: string, detail: string): void {
    this.stages.push({ id, status: "blocked", route: this.route(), detail: redact(detail) });
    this.info.annotations.push({ type: "blocked", description: `${id}: ${redact(detail)}` });
  }

  async shot(name: string): Promise<void> {
    await this.page.evaluate(() => document.fonts.ready.then(() => undefined));
    const file = this.info.outputPath(`${name}.png`);
    await this.page.screenshot({ path: file, fullPage: false, animations: "disabled", timeout: 30_000 });
    await this.info.attach(name, { path: file, contentType: "image/png" });
  }

  async noFatalBoundary(): Promise<void> {
    await expect(this.page.locator("body")).not.toContainText(/Application error:|Something went wrong|Internal Server Error/);
    expect(this.events.filter((event) => event.kind === "page-exception"), "Uncaught browser exceptions").toEqual([]);
  }

  async finish(): Promise<void> {
    const diagnostic = { title: this.info.title, status: this.info.status, stages: this.stages, events: this.events,
      failures: this.info.errors.map((error) => redact(error.message ?? "Unknown assertion error")) };
    const file = this.info.outputPath("diagnostics.json");
    await writeFile(file, JSON.stringify(diagnostic, null, 2));
    await this.info.attach("diagnostics", { path: file, contentType: "application/json" });
  }
}

export const test = base.extend<{ audit: Audit }>({
  audit: [async ({ page, context }, provide, info) => {
    const audit = new Audit(page, info);
    await context.tracing.start({ screenshots: true, snapshots: true, sources: false });
    try { await provide(audit); }
    finally {
      try { await audit.finish(); }
      finally {
      const keep = info.status !== "passed" || info.annotations.some((annotation) => annotation.type === "blocked") || process.env.E2E_MODE === "diagnostic";
      if (keep) {
        const raw = info.outputPath("private-raw-trace.zip");
        const clean = info.outputPath("trace.zip");
        const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../..");
        try {
          await context.tracing.stop({ path: raw });
          const python = path.join(root, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
          const scrub = spawnSync(python, [path.join(root, "scripts/e2e-scrub-trace.py"), raw, clean], { stdio: "pipe" });
          if (scrub.status !== 0) throw new Error("Trace scrub failed; unsafe raw trace removed, no trace attached");
          await info.attach("sanitised-trace", { path: clean, contentType: "application/zip" });
        } finally { await unlink(raw).catch((error: NodeJS.ErrnoException) => { if (error.code !== "ENOENT") throw error; }); }
      } else await context.tracing.stop();
      }
    }
  }, { auto: true }],
});

export { expect };
