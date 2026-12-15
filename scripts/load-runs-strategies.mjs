#!/usr/bin/env node
/*
 * Local load test for the Runs and Strategies pages.
 *
 * It measures what one page render costs, in milliseconds and in backend
 * requests, at graduated concurrency. Backend calls are counted from the API's
 * access log rather than inferred, because only the API knows what arrived.
 *
 *   node scripts/load-runs-strategies.mjs \
 *     --base http://127.0.0.1:3105 --path /runs \
 *     --levels 1,2,4,8 --requests 8 --expected-runs 7 \
 *     --api-log .cache/load/api.log --db .cache/load/clean7.sqlite \
 *     --label fixed --out .cache/load/runs-7-fixed.json
 *
 * Local only. It never leaves loopback.
 */
import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { setTimeout as delay } from "node:timers/promises";

function parseArgs(argv) {
  const args = {};
  for (let index = 0; index < argv.length; index += 1) {
    const token = argv[index];
    if (!token?.startsWith("--")) continue;
    const key = token.slice(2);
    const value = argv[index + 1];
    if (value === undefined || value.startsWith("--")) {
      throw new Error(`--${key} needs a value`);
    }
    args[key] = value;
    index += 1;
  }
  return args;
}

const args = parseArgs(process.argv.slice(2));
const base = args.base ?? "http://127.0.0.1:3105";
const path = args.path ?? "/runs";
const levels = (args.levels ?? "1,2,4,8").split(",").map((value) => Number(value.trim()));
const requests = Number(args.requests ?? 8);
const label = args.label ?? "unlabelled";
const expected = Number(args["expected-runs"]);
if (!args["api-log"] || !args.db) throw new Error("Supply --api-log and --db for the same sandbox");
const apiLog = resolve(args["api-log"]);
const out = args.out ? resolve(args.out) : null;
const timeoutMs = Number(args.timeout ?? 120_000);

for (const level of levels) {
  if (!Number.isInteger(level) || level < 1 || level > requests || level > 8) throw new Error(`bad level ${level}`);
}
if (!Number.isInteger(requests) || requests < 1 || requests > 64) throw new Error("bad --requests");
if (!Number.isInteger(expected) || expected < 0 || expected > 200) throw new Error("supply --expected-runs 0..200");
if (!["/runs", "/strategies"].includes(path)) throw new Error("use --path /runs or /strategies");
if (!/^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?$/.test(base)) {
  throw new Error("--base must be a loopback origin");
}

const url = new URL(path, base).toString();
const db = new DatabaseSync(resolve(args.db), { readOnly: true });
const ids = db.prepare("SELECT id FROM runs WHERE owner IS NULL ORDER BY started_at DESC, id LIMIT 200")
  .all().map(row => row.id);
db.close();
if (ids.length !== expected) throw new Error(`Sandbox has ${ids.length} visible rows; expected ${expected}`);

function readLog() {
  return readFileSync(apiLog, "utf8");
}

const CALL_LINE = /"(?:GET|POST|PUT|PATCH|DELETE) ([^ ?"]+)[^"]*"/g;

function countCalls(text) {
  const calls = {};
  for (const match of text.matchAll(CALL_LINE)) {
    const route = match[1];
    if (route === undefined) continue;
    calls[route] = (calls[route] ?? 0) + 1;
  }
  return calls;
}

function percentile(sorted, fraction) {
  if (sorted.length === 0) return null;
  const index = Math.min(sorted.length - 1, Math.ceil(fraction * sorted.length) - 1);
  return sorted[index];
}

async function one() {
  const started = performance.now();
  let status = 0;
  let bytes = 0;
  let error = null;
  try {
    const response = await fetch(url, {
      headers: { accept: "text/html" },
      signal: AbortSignal.timeout(timeoutMs),
      redirect: "manual",
    });
    status = response.status;
    const body = await response.text();
    bytes = Buffer.byteLength(body, "utf8");
    // An RSC boundary can stream a failed render with HTTP 200. These sandbox
    // histories use run_<hex> identities, including the synthetic sizing rows.
    const rendered = new Set(body.match(/\brun_[0-9a-f]+\b/g));
    const marker = path === "/strategies" ? "My strategies" : expected === 0 ? "No runs yet" : "Total runs";
    if (status !== 200 || !body.includes(marker) || !body.includes("</html>") ||
        rendered.size !== expected || ids.some(id => !rendered.has(id))) {
      error = `Incomplete or mismatched render: HTTP ${status}, ${rendered.size}/${expected} run IDs`;
    }
  } catch (cause) {
    error = cause instanceof Error ? cause.message : String(cause);
  }
  return { ms: performance.now() - started, status, bytes, error };
}

async function level(concurrency) {
  const logBefore = readLog().length;
  const samples = [];
  let cursor = 0;
  const workers = Array.from({ length: Math.min(concurrency, requests) }, async () => {
    for (;;) {
      const index = cursor;
      cursor += 1;
      if (index >= requests) return;
      const sample = await one();
      samples.push(sample);
      if (sample.error !== null) cursor = requests;
    }
  });
  const started = performance.now();
  await Promise.all(workers);
  const elapsed = performance.now() - started;
  // A failed stream can end before the other in-flight reads reach the log.
  if (samples.some(sample => sample.error)) await delay(1500);
  const log = readLog().slice(logBefore);
  const delta = countCalls(log);
  const backendErrors = log.match(/HTTP\/\d\.\d" [45]\d\d/g) ?? [];

  const ok = samples.filter((sample) => sample.error === null);
  const failures = samples.filter(
    (sample) => sample.error !== null || sample.status < 200 || sample.status >= 400,
  );
  const latencies = ok.map((sample) => sample.ms).sort((a, b) => a - b);
  const mean = latencies.length === 0 ? null : latencies.reduce((a, b) => a + b, 0) / latencies.length;
  const totalCalls = Object.values(delta).reduce((a, b) => a + b, 0);
  const expectedCalls = { "/api/pools": samples.length, "/api/runs": samples.length * (expected === 200 ? 2 : 1) };
  for (const id of ids) {
    expectedCalls[`/api/runs/${id}`] = samples.length;
    if (args.profile === "baseline") expectedCalls[`/api/runs/${id}/risk-events`] = samples.length;
  }
  const verifiedCalls = Object.keys(delta).length === Object.keys(expectedCalls).length &&
    Object.entries(expectedCalls).every(([route, count]) => delta[route] === count);

  return {
    concurrency,
    requests: samples.length,
    failures: failures.length, samples, backendErrors,
    failureDetail: failures.slice(0, 5).map((sample) => ({
      status: sample.status,
      error: sample.error,
    })),
    p50: percentile(latencies, 0.5),
    p95: percentile(latencies, 0.95),
    worst: latencies.length === 0 ? null : Math.max(...latencies),
    mean,
    rps: elapsed === 0 ? null : (ok.length / elapsed) * 1000,
    bytesMean: Math.round(samples.reduce((a, s) => a + s.bytes, 0) / samples.length),
    verifiedCalls,
    backendCalls: totalCalls,
    callsPerRender: totalCalls / samples.length,
    callsByPath: delta,
  };
}

if (args.warmup !== "0") {
  const warm = await one();
  if (warm.error !== null) throw new Error(`warm-up request failed: ${warm.error}`);
}

const results = [];
for (const concurrency of levels) {
  const result = await level(concurrency);
  results.push(result);
  process.stderr.write(
    `${label} ${path} c=${concurrency} p50=${result.p50?.toFixed(0) ?? "n/a"}ms ` +
      `p95=${result.p95?.toFixed(0) ?? "n/a"}ms calls/render=${result.callsPerRender?.toFixed(2) ?? "n/a"} ` +
      `failures=${result.failures} backendErrors=${result.backendErrors.length} verifiedCalls=${result.verifiedCalls}\n`,
  );
  if (result.failures || result.backendErrors.length || !result.verifiedCalls) {
    process.exitCode = 1;
    break;
  }
}

const document = {
  label,
  url,
  expected,
  requests,
  measuredAt: new Date().toISOString(),
  levels: results,
};

if (out !== null) writeFileSync(out, `${JSON.stringify(document, null, 2)}\n`);

const header = "| concurrency | renders | failures | p50 ms | p95 ms | worst ms | renders/s | calls/render | mean bytes |";
const rule = "| --- | --- | --- | --- | --- | --- | --- | --- | --- |";
const rows = results.map(
  (result) =>
    `| ${result.concurrency} | ${result.requests} | ${result.failures} | ${result.p50?.toFixed(0) ?? "n/a"} | ` +
    `${result.p95?.toFixed(0) ?? "n/a"} | ${result.worst?.toFixed(0) ?? "n/a"} | ` +
    `${result.rps?.toFixed(2) ?? "n/a"} | ${result.callsPerRender?.toFixed(2) ?? "n/a"} | ` +
    `${result.bytesMean ?? 0} |`,
);
process.stdout.write([header, rule, ...rows].join("\n") + "\n");
