# AI strategy implementation plan

## Scope and safeguards

Implement against the existing Python engine and Next.js application, not the
older all-TypeScript architecture sketch. Preserve the pre-existing uncommitted
builder, persistence, dataset and replay work. No paid market-data requests, new
dependencies, live orders or server-side AI proxy are authorised by this work.

## Work queue

- [x] Reconnaissance and strategy lifecycle trace.
- [x] Canonical strategy specification, strict import/export and drift tests.
- [x] Browser-only provider adapters and encrypted local credential vault.
- [x] Integrate conversational drafts and explicit review into the real builder.
- [x] Verify proposal privacy, explicit save, encrypted storage and cancellation.
- [ ] **In progress:** close final build/test evidence; record the incomplete-cache
  block on save-ready/backtest/report without weakening data eligibility.
- [ ] Independent reviews, documentation, full project gates and checkpoint commit
  only if the integrated gates pass.

## Acceptance

One canonical, engine-validated strategy flows through manual creation, JSON
import and AI proposals. Generation/import never saves or runs. Credentials and
conversations never enter application requests. Provider tests use labelled
mocks unless live connectivity is explicitly exercised. Historical runs retain
their existing immutable snapshots. Report partial features honestly.

## Available tooling

- Local tools: read, glob, grep, patch, PowerShell, question, skills, subagents.
- MCP servers: OpenCode, Playwright, 21st, Hugeicons, CoinGecko Docs, Web3Auth.
- Relevant installed skills: frontend-design-guidelines, impeccable, shadcn,
  accessibility-testing, no-ai-design-slop, web-design-guidelines, testing,
  security-audit, api-integration, human-in-the-loop and code-review. The complete
  skill catalogue is supplied by the harness; no new global installs are needed.
- Agents: explore (local reconnaissance), general (bounded implementation),
  free-review (independent read-only review). At most two children active.
- Slash commands/plugins: no additional plugin or slash-command inventory is
  exposed by this session. Do not infer unavailable capabilities.

## Task-to-tool map

Contract trace: local reads plus Explore. UI: existing components, Impeccable,
frontend craft guidance and 21st structures. Provider protocol: official public
documentation. Security and test gaps: Free-review. Verification: existing
pytest/Vitest gates and Playwright MCP on the real route.
