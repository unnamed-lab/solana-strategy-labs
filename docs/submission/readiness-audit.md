# Submission readiness audit: Strategy Lab

Audit date: 14 December 2026. Statuses: VERIFIED (evidence confirms),
NEEDS ATTENTION (problem or gap found), UNVERIFIED (insufficient evidence),
BLOCKED (a dependency prevents verification). Nothing is marked VERIFIED on
an assumption. No external publish, submit or post was performed.

Challenge source read: Superteam Earn listing, Long Tail Trading and
Financial Markets track (fetched this session). Key requirements extracted:
live app or demo link (repo link only if no UI), public GitHub repo, demo
video up to 3 minutes viewable by anyone with the link, README with setup
steps and `.env.example` (no real keys), short "How CoinGecko API is used"
and "How Solana is used" sections, 2 to 4 screenshots or GIFs, attribution
per the CoinGecko guide, project built during the hackathon, CoinGecko data
core to the product, meaningful Solana use, no committed API keys.

## A. Live link: BLOCKED

- No deployment URL exists anywhere in the repository. Searches found only
  localhost ports, `lab.example.org` placeholders in
  `docs/deployment/ENVIRONMENT_VARIABLES.md`, and the local evaluation
  harness in `docs/deployment/PUBLIC_EVALUATION_RESULTS.md`.
- `docs/deployment/JUDGE_ACCESS_PLAN.md` describes judge access setup on "a
  separate HTTPS environment" with every hosted-acceptance box still
  unchecked. `docs/implementation/PROJECT_STATE.md` records: "Hosted access,
  TLS, restore, ingress and approved feed budget are outstanding. No public
  cutover." Release is on hold (DEPLOY-001 BLOCKED in the task ledger).
- Manual step: deploy the HTTPS environment with a preloaded
  provenance-checked pool per JUDGE_ACCESS_PLAN, set `SITE_URL`,
  `WEB_ORIGIN`, `SIWS_DOMAIN`, `API_MODE=live` and `API_BASE_URL` per
  ENVIRONMENT_VARIABLES, then load-test the homepage and one cached run
  before submitting any URL. Until then, graphics and the thread link only
  the verified repository and the local README setup.

## B. Public GitHub repository: VERIFIED

- Remote origin: `https://github.com/unnamed-lab/solana-strategy-labs.git`.
- `gh repo view unnamed-lab/solana-strategy-labs` returned visibility
  `PUBLIC` with the same URL, checked this session. No visibility change was
  made.

## C. README: NEEDS ATTENTION

What a judge gets today (root `README.md`, working tree):

- Project overview and simulation-only scope: present.
- Prerequisites: Python 3.12+, current Node LTS, pnpm 12.11.2; run commands
  `pnpm install`, `pnpm setup`, `pnpm --dir web install --frozen-lockfile`,
  `pnpm api`, `pnpm --dir web dev`, Lab on port 3000: present and matching
  `package.json`.
- Environment setup: points to `.env.example` (labelled by owning service,
  all secret values empty) and RUNBOOK; `pnpm seed -- --pool ... --tf 1h
  --days 30` previews an import, `pnpm budget` gates provider calls: present.
- Database: local SQLite default via `DB_PATH`; hosted PostgreSQL via
  `DATABASE_URL` documented in `docs/deployment/ENVIRONMENT_VARIABLES.md`:
  present, split across files.
- Limitations: honest and prominent (empty database cannot run a historical
  experiment, cache-dependent coverage, survivorship caveats, engine 0.9.0
  methodology, reproduction via `pnpm cli reproduce <runId>`): present.
- "How CoinGecko API is used" and "How Solana is used" sections: present
  (README lines 53 to 75), matching the verified endpoints and off-chain
  engine in superteam-answers.md.
- No secrets in README: present (none found).

Gaps blocking a fully VERIFIED grade:

1. No screenshots or GIFs are embedded in the root README (challenge asks
   for 2 to 4). The new graphics live in `docs/submission/graphics/` ready
   to link; adding them is a manual edit by the owner because the working
   tree README already carries unrelated uncommitted changes.
2. Local run needs an operator-prepared database with verified CoinGecko
   history; a bare clone cannot run the Lab path until `pnpm seed` is
   authorised. This is stated in the README, but judges should expect the
   dry-run preview first.
3. "Built during the hackathon" head: README states "Built during the
   December 2026 hackathon. Licence pending." No separate-feature statement
   is needed as the whole project was built in window.

## D. Demo video: duration VERIFIED, public link BLOCKED

- File: `video/production/strategy-lab-preview.mp4` (26.8 MB local copy;
  identical render also at
  `video/production/project/renders/project_2026-12-14_18-42-25.mp4`).
- Duration measured with ffprobe this session: 110.8 seconds (1:51), inside
  the 180 second limit. No edit needed.
- No public hosting URL (YouTube, Loom or X) exists in the repository, so
  the "viewable by anyone with the link" requirement is BLOCKED until the
  owner uploads and records the URL. Manual step: upload the preview file,
  confirm the link needs no login, add it to the submission and README.

## E. Short answers: VERIFIED

- `docs/submission/superteam-answers.md` holds the three form answers.
- Q2 endpoints verified against `ingest/client.py` and `ingest/pools.py`;
  Q3 Solana scope verified against `api/auth.py`, `api/anchor.py`, README
  architecture and `docs/marketing/capabilities.md`. Wallet anchoring is
  described as in development (backend only); paper sessions experimental;
  no on-chain execution claimed.

## F. Secrets and API keys: VERIFIED (tracked-tree scan)

- `scripts/secret_scan.py` run this session: "secret scan: clean", exit 0.
  Scope per its header: tracked-file contents for CoinGecko `CG-` keys,
  assigned API keys, private key blocks, AWS keys and Solana secret-key
  arrays. It skips binary assets and itself.
- `git ls-files` shows only `.env.example` files tracked (root and web),
  both with empty secret values. `.env` files are gitignored.
- Limits: gitleaks is not installed in this environment, so a full-history
  gitleaks pass was not run. Manual step: run
  `gitleaks detect --no-git` (or CI secret scanning) before submitting.
- No key material was printed in this audit, the graphics, or the thread.

## Checklist summary

| Item | Status | Evidence |
| --- | --- | --- |
| Live link works | BLOCKED | No URL in repo; DEPLOY-001 blocked, hosted checks unchecked |
| GitHub repo public | VERIFIED | gh repo view PUBLIC, unnamed-lab/solana-strategy-labs |
| README judge-runnable | NEEDS ATTENTION | Setup present; screenshots not embedded; needs seeded DB |
| Demo video <= 3 min | VERIFIED (duration) / BLOCKED (public link) | ffprobe 110.8s; no hosted URL found |
| CoinGecko + Solana answers | VERIFIED | superteam-answers.md vs code |
| No secrets committed | VERIFIED (tracked scan) | secret_scan.py clean; history gitleaks not run |

## Remaining manual actions

1. Deploy HTTPS evaluation environment, verify homepage plus one cached run,
   then add the live URL to post 6 and graphic 06 (single-line re-export).
2. Upload `strategy-lab-preview.mp4` publicly and record the URL.
3. Embed 2 to 4 graphics from `docs/submission/graphics/` in the root
   README screenshots section; resolve the pending licence line.
4. Run a gitleaks history scan before submitting.
5. Post the thread from x-thread.md (manual X action, unverified account,
   all posts verified at 280 characters or fewer) and submit on Superteam
   Earn before the deadline shown on the listing Submit button.
