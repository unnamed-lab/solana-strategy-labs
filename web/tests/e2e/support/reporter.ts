import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import type { Reporter, TestCase, TestResult, FullResult } from "playwright/types/testReporter";

import { redact } from "./redact";

interface Row { name: string; status: string; durationMs: number; annotations: TestCase["annotations"]; errors: string[]; evidence: string[]; diagnostics: unknown }

export default class AuditReporter implements Reporter {
  private readonly rows: Row[] = [];

  onTestEnd(test: TestCase, result: TestResult): void {
    const diagnostic = result.attachments.find((attachment) => attachment.name === "diagnostics")?.path;
    this.rows.push({ name: test.titlePath().join(" > "), status: result.status, durationMs: result.duration,
      annotations: test.annotations.map((annotation) => ({ ...annotation, description: redact(annotation.description ?? "") })),
      errors: result.errors.map((error) => redact(error.message ?? "Unknown error")),
      evidence: result.attachments.flatMap((attachment) => attachment.path ? [path.relative(process.env.E2E_OUTPUT!, attachment.path).replaceAll("\\", "/")] : []),
      diagnostics: diagnostic ? JSON.parse(readFileSync(diagnostic, "utf8")) : null });
  }

  onEnd(result: FullResult): void {
    const output = process.env.E2E_OUTPUT!;
    const counts = { passed: 0, failed: 0, skipped: 0, blocked: 0 };
    for (const row of this.rows) {
      if (row.status === "skipped") counts.skipped++;
      else if (row.status !== "passed") counts.failed++;
      else if (row.annotations.some((annotation) => annotation.type === "blocked")) counts.blocked++;
      else counts.passed++;
    }
    const summary = { executedAt: new Date().toISOString(), status: result.status, counts, tests: this.rows };
    writeFileSync(path.join(output, "results.json"), JSON.stringify(summary, null, 2));
    const lines = ["# Playwright execution report", "", `Executed: ${summary.executedAt}`, `Profile: ${process.env.E2E_MODE}`, `Passed ${counts.passed}; failed ${counts.failed}; skipped ${counts.skipped}; blocked ${counts.blocked}.`, "",
      "A blocked journey is not a successful demo, even when Playwright exits zero after checking the safe refusal. HTTP failures are observations, not automatically confirmed defects. Negative tests label expected statuses. No response bodies or request headers are retained in diagnostics.", ""];
    for (const row of this.rows) {
      lines.push(`## ${row.name}`, `Status: ${row.status}; ${row.durationMs} ms`, ...row.annotations.map((item) => `- ${item.type}: ${item.description}`),
        ...row.errors.map((error) => `\n\`\`\`text\n${error}\n\`\`\``), ...row.evidence.map((file) => `- [${path.basename(file)}](${file})`), "");
    }
    writeFileSync(path.join(output, "REPORT.md"), lines.join("\n"));
  }
}
