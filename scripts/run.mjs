#!/usr/bin/env node
// Cross-platform entry point so `pnpm check` works the same on Windows, macOS and Linux.
// Resolves the local virtualenv interpreter, then delegates to the CLI or the toolchain.
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const isWindows = process.platform === "win32";
const venvPython = join(root, ".venv", isWindows ? "Scripts/python.exe" : "bin/python");

function fail(message) {
  console.error(`\n  ${message}\n`);
  process.exit(1);
}

function python() {
  if (!existsSync(venvPython)) {
    fail("No virtualenv found. Run `pnpm setup` first.");
  }
  return venvPython;
}

function run(command, args, options = {}) {
  const result = spawnSync(command, args, {
    cwd: options.cwd ?? root,
    stdio: "inherit",
    shell: options.shell ?? false,
    env: { ...process.env, PYTHONPATH: join(root, "backend", "src"), ...options.env },
  });
  if (result.error) fail(result.error.message);
  if (result.status !== 0) process.exit(result.status ?? 1);
}

function webExists() {
  return existsSync(join(root, "web", "package.json"));
}

function runWeb(script) {
  if (!webExists()) {
    console.log(`  web/ not scaffolded yet, skipping ${script}`);
    return;
  }
  const pnpm = isWindows ? "pnpm.cmd" : "pnpm";
  run(pnpm, ["--dir", "web", "run", script], { shell: isWindows });
}

const task = process.argv[2];
// `pnpm seed -- --pool x` forwards a bare `--`; drop it before parsing.
const args = process.argv.slice(3).filter((value) => value !== "--");

switch (task) {
  case "setup": {
    const py = isWindows ? "python" : "python3";
    if (!existsSync(venvPython)) {
      run(py, ["-m", "venv", resolve(root, ".venv")]);
    }
    run(python(), ["-m", "pip", "install", "--upgrade", "pip", "--quiet"]);
    run(python(), ["-m", "pip", "install", "--quiet", "-e", resolve(root, "backend", "[dev]")]);
    console.log("\n  Backend ready. Copy .env.example to .env and add your key.\n");
    break;
  }
  case "lint":
    run(python(), ["-m", "ruff", "check", "backend"]);
    run(python(), ["-m", "ruff", "format", "--check", "backend"]);
    break;
  case "typecheck":
    run(python(), [
      "-m",
      "mypy",
      "--config-file",
      "backend/pyproject.toml",
      "backend/src",
      "backend/tests",
    ]);
    break;
  case "test":
    run(python(), ["-m", "pytest", "backend/tests"]);
    break;
  case "test:market-data":
    run(python(), ["-m", "pytest", "-c", "backend/pyproject.toml", "backend/integration_tests", ...args]);
    break;
  case "check":
    run(python(), ["-m", "ruff", "check", "backend"]);
    run(python(), ["-m", "ruff", "format", "--check", "backend"]);
    run(python(), [
      "-m",
      "mypy",
      "--config-file",
      "backend/pyproject.toml",
      "backend/src",
      "backend/tests",
    ]);
    run(python(), ["-m", "pytest", "backend/tests"]);
    run(python(), [resolve(root, "scripts", "secret_scan.py")]);
    run(python(), [resolve(root, "scripts", "check_boundaries.py")]);
    runWeb("check");
    break;
  case "web":
    runWeb(args[0] ?? "check");
    break;
  case "api":
    run(python(), ["-m", "uvicorn", "strategy_lab.api.app:app", "--reload", "--port", "8000"]);
    break;
  case "worker":
    run(python(), ["-m", "strategy_lab.worker", ...args]);
    break;
  case "seed":
    run(python(), ["-m", "strategy_lab.cli", "seed", ...args]);
    break;
  case "seed-universe":
    run(python(), ["-m", "strategy_lab.ingest.seed_universe", ...args]);
    break;
  case "universe":
    run(python(), ["-m", "strategy_lab.cli", "universe", ...args]);
    break;
  case "budget":
    run(python(), ["-m", "strategy_lab.cli", "budget", ...args]);
    break;
  case "budget:note":
    run(python(), ["-m", "strategy_lab.cli", "budget", "note", ...args]);
    break;
  case "cli":
    run(python(), ["-m", "strategy_lab.cli", ...args]);
    break;
  case "dev":
    console.log("  Start the API with `pnpm api` and the web app with `pnpm --dir web dev`.");
    break;
  default:
    fail(
      `Unknown task "${task ?? ""}". Try: setup, check, test, lint, typecheck, web, api, worker, seed, seed-universe, cli.`,
    );
}
