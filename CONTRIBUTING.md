# Contributing to Strategy Lab

Pip waves hello. He is the Strategy Lab mark standing up, and he guards one
thing above all: the numbers must stay honest. The workflow below keeps them
that way. Full rules live in [AGENTS.md](AGENTS.md); this page is the short
version.

![Contributing in four steps, explained by Pip](docs/submission/graphics/infographic-contributing.png)

## Before you start

- Read the resume checklist in `AGENTS.md`, then
  [current state](docs/implementation/PROJECT_STATE.md) and the
  [task ledger](docs/implementation/TASK_LEDGER.md). Reuse task IDs.
- Simulation only. No code path may place a live order, hold exchange keys,
  or import a swap/exchange trading SDK.
- Never commit secrets. `.env`, caches, databases and build output stay
  uncommitted. All CoinGecko calls go through `backend/src/strategy_lab/ingest`.

## Setup

```bash
pnpm install
pnpm setup
pnpm --dir web install --frozen-lockfile
cp .env.example .env   # then fill values locally; never commit .env
```

## Making a change

1. One logical change per commit. Stage explicit paths only, never
   `git add .`, and preserve other sessions' uncommitted work.
2. Fix minimally with a failing test first. Never weaken an assertion,
   skip a failing test, or change engine semantics to force green.
3. Run the gate before committing:

```bash
pnpm check                 # Ruff, mypy, backend tests, scans, web check
pnpm --dir web test        # Vitest only
```

Browser-visible changes also need a real Playwright pass; see
`docs/qa/e2e-test-plan.md`.

## Commits

Conventional commits, imperative mood, subject under 72 characters, body
explaining why when it is not obvious. UK English, plain sentences, no em
dashes. Update `PROJECT_STATE.md`, `TASK_LEDGER.md` and `SESSION_LOG.md` in
the same commit when status changes. Push only when explicitly asked.

Pip checks the gate. If it is red, find the root cause before anything else.
