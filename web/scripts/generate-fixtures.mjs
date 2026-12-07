#!/usr/bin/env node
/**
 * Run a Python fixture generator with the repository virtualenv.
 *
 * The generators import the backend package, so they must run under the Python
 * that has pydantic and the rest of `backend/` installed. This launcher finds
 * `.venv` at the repository root and fails with a clear message if it is absent,
 * rather than silently falling back to a system Python that cannot import it.
 *
 *   node scripts/generate-fixtures.mjs             # the web fixtures
 *   node scripts/generate-fixtures.mjs indicators  # the indicator golden file
 */
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(here, "..", "..");
const target = process.argv[2] === "indicators" ? "generate_indicator_golden.py" : "generate_fixtures.py";

const candidates = [
  join(repoRoot, ".venv", "Scripts", "python.exe"),
  join(repoRoot, ".venv", "bin", "python"),
];

const python = candidates.find((path) => existsSync(path));
if (!python) {
  console.error(
    "No virtualenv found. Create one at .venv and install the backend:\n" +
      "  python -m venv .venv\n" +
      "  .venv/Scripts/pip install -e backend   (or .venv/bin/pip on POSIX)",
  );
  process.exit(1);
}

const result = spawnSync(python, [join(here, target)], {
  cwd: repoRoot,
  stdio: "inherit",
  env: { ...process.env, PYTHONIOENCODING: "utf-8" },
});

if (result.error) {
  console.error(result.error.message);
  process.exit(1);
}
process.exit(result.status ?? 1);
