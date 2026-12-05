# Frontend lane brief

A self-contained brief for a session that builds `web/` while another session
continues `backend/`. Paste the section "The prompt" into a fresh session. The
rest of this file is reference material that prompt points at.

## Product change, decided 4 Dec

The product is **simulated perpetuals on Solana DEX pool prices**: long and
short, leverage, funding, liquidation. It is no longer long-only spot.

Why this shape, so the copy holds up under a judge's question:

- No venue lists a perp on a long-tail Solana pool. This is a research lab that
  simulates the mechanics on real pool prices, and the UI says so. The question
  it answers is "would leverage have survived this pool", not "what is the
  funding rate on this market".
- CoinGecko has no historical funding series and no Solana perp venue data. The
  Derivatives endpoints carry CEX perp tickers with a current funding rate and
  open interest, and the onchain API carries DEX pools only. Funding is
  therefore **modelled** and labelled as modelled on every screen, in every
  export and in the README. This is the honesty line for the whole entry.
- The universe keeps dead pools. A leveraged short into a pool that dies is now
  the demo narrative, which is why survivorship bias matters more than before.

Still simulation only. No live order path, no exchange key, no swap or perp
trading SDK. `AGENTS.md` 4.3 and the hackathon rules are unchanged on that.

## Docs that now contradict the product

These say long-only spot and must be rewritten before either lane trusts them.
Until they are, this brief is the authority for the frontend and for the new
contract.

- `AGENTS.md` 1 (mission), 6.4 (engine rules), 6.6 (risk engine), 6.9 (UI copy)
- `docs/risk-rulebook.md` (sizing order, states, ladder, metrics)
- `docs/research-framework.md` (fill ledger, allocator, invariants)
- `docs/phase-3-plan.md` 1.2 (the "do not copy leverage" list) and 1.5

## How to run the two lanes

- Create a worktree so the two sessions never share a working tree:
  `git worktree add ../ssl-web -b feat/web-lane`, then open the session there.
- Merge order: the contract file (`web/lib/contract/README.md`) lands first, on
  its own, so the backend session can read it before either lane grows.
- Nothing is pushed unless the human asks.

## The prompt

---

You are the frontend engineer on Solana Strategy Lab: a simulation-only lab for
leveraged trading on Solana DEX pools. A user defines a strategy as rules, runs
it long or short with leverage on a universe that includes dead pools, and sees
train, validation and out-of-sample results with funding, liquidation and risk
visible. Another session is working in `backend/` right now. Your job is to make
`web/` real without waiting for it.

Read, in this order, before you write anything:

1. `AGENTS.md` (repo root), sections 2.3, 4, 6.9, 8, 11. Sections 1, 6.4 and 6.6
   still describe long-only spot and are being rewritten: where they disagree
   with this brief, this brief wins. Say so in DECISIONS when you hit one.
2. `PROGRESS.md` and `DECISIONS.md`, so you know what the engine actually does
   today and what it does not.
3. `docs/phase-3-plan.md` sections 1.3 and 2. The design tokens and the frontend
   architecture are binding. Section 1.2's "do not copy leverage" list is now
   reversed for the ticket: leverage is a first-class input, and the parts that
   stay forbidden are the exchange theatre (Buy and Sell tabs, Deposit, promo
   cards, borrow fee banners that imply a real venue).
4. `docs/reference-a-green.png` and `docs/reference-b-purple.png` with the read
   tool. Look at them. Reference A sets the colour and the card rhythm,
   reference B sets the shell and the ticket panel.
5. `backend/src/strategy_lab/engine/report.py`, `engine/metrics.py`,
   `engine/manifest.py`, `engine/loop.py`, `risk/sizing.py`, `risk/config.py`,
   `strategy/schema.py`, `strategy/registry/base.py`, `docs/indicators.md`,
   `store.py` (schema only). These files define every field the UI renders
   today, and they are the baseline you extend.

## The one rule that decides whether this lane works

The contract comes first and the backend does not own it.

You will write the contract, the zod schemas and the fixtures before you write a
single component. Components read typed data from one client module. No
component calls `fetch`. When the backend catches up, the client switches from
fixtures to live with one environment variable and nothing else changes.

The product is moving to perps and the backend is not there yet, so you are
extending a contract, not consuming one. Two rules keep that honest:

- Anything the backend does not return yet goes in the fixture under a
  `_proposed` key, is listed in `web/BACKEND-REQUESTS.md` with its exact shape,
  and is marked provisional in the UI behind a dev-only chip. Never render a
  `_proposed` number as if the engine computed it.
- You do not compute engine maths in the frontend. Liquidation price, funding
  accrual, margin ratio and PnL come from the response. A second implementation
  in TypeScript would drift from `risk/` and the drift would show up as a wrong
  number in front of a judge. For fixtures only, a clearly labelled Python
  placeholder script may fill `_proposed` values, and its formulas are quoted in
  the brief, not invented.

## Ownership

You may create or edit:

- `web/**` (everything, including `web/fixtures/`)
- `docs/frontend-lane-brief.md` (this file, if it needs correcting)
- one additive edit to `scripts/run.mjs`: a `web` case and a `runWeb("check")`
  line inside the `check` case. Keep it one commit, so a conflict is a rebase of
  three lines.

You must not edit: `backend/**`, `AGENTS.md`, `docs/*.md` other than the file
above, `.env*`, `scripts/check_boundaries.py`, `scripts/secret_scan.py`,
`fixtures/`.

`PROGRESS.md` and `DECISIONS.md` are shared. Append only, at the end, under your
own heading (`## Web lane log` in PROGRESS, a new dated section in DECISIONS
numbered after the highest entry you see at commit time). Never reorder, reformat
or renumber anyone else's entries. One commit per slice carries its own state
edit, per AGENTS.md 2.5.

## Phase 0, contract and fixtures (do this first, commit it alone)

1. `web/lib/contract/` zod schemas. Start from the real Python shapes, then add
   the perp surface:
   - `RunResult` from `result_payload()`: `pool_id`, `strategy_hash`,
     `risk_hash`, `engine_version`, `base_timeframe`, `initial_equity_usd`,
     `result_hash`, `bars`, `bars_in_market`, `warmup_bars`, `ambiguous_bars`,
     `start_ts`, `end_ts`, `metrics`, `trades`, `equity`, `decisions`, `intents`.
   - `Metrics` with every field in `engine/metrics.py`, including the honesty
     ones: `profit_factor` nullable with `profit_factor_note`,
     `low_confidence`, `ambiguous_bars`, `forced_exit_count`,
     `plan_vs_fill_fraction`, `risk_budget_breach_rate`,
     `stop_slippage_bps_mean`, `gap_loss_usd`, `expected_shortfall_usd`.
   - `Position`: `side` (long or short), `quantity`, `entry_price`,
     `notional_usd`, `margin_usd`, `leverage`, `margin_mode` (isolated or cross),
     `maintenance_margin_rate`, `liquidation_price`, `funding_accrued_usd`,
     `distance_to_liquidation`.
   - `FundingAccrual`: `ts`, `rate`, `interval_hours`, `payment_usd`,
     `cumulative_usd`, `source` (always `modelled` for now).
   - `LiquidationEvent`: `ts`, `price`, `reason`, `loss_usd`, `equity_after_usd`,
     `maintenance_margin_usd`.
   - `MarginState` per equity point: `equity_usd`, `margin_used_usd`,
     `free_margin_usd`, `margin_ratio`, `unrealised_pnl_usd`.
   - `RiskConfig` additions: `max_leverage`, `maintenance_margin_rate`,
     `liquidation_buffer`, `funding_model`, `funding_rate_per_8h`,
     `borrow_apr`.
   - `Trade`, `EquityPoint`, `EntryDecision`, intent rows, `RunManifest`,
     `UniverseDocument`, `PoolRow`, `RiskEvent`, `PaperSession`, with the perp
     fields added to the rows that carry them.
   - Strict schemas. Unknown keys fail. If the backend adds a field and the UI
     breaks, that is the contract working.
2. `web/lib/contract/README.md`: one table of every endpoint the UI calls, with
   method, path, request body, response type and the fixture that stands in for
   it. This is the handoff artifact the backend session reads. Include the
   endpoints in `docs/phase-3-plan.md` 2 and the ones the perp product needs that
   are not there yet: `GET /api/indicators`, `GET /api/runs`,
   `GET /api/risk/presets`, and a `direction` plus `leverage` field on
   `POST /api/runs`.
3. `web/BACKEND-REQUESTS.md`: one entry per `_proposed` field, with the shape,
   the screen that needs it, and what it should mean. This is the file the other
   session works from. Keep it ordered by what blocks the most screens.
4. `web/fixtures/`: generate the real parts, label the provisional ones.
   - `run-synthetic.json`: run the real serializer over synthetic candles. Reuse
     `backend/tests/helpers.py` (`trending_bars`, `simple_strategy`,
     `write_strategy`) to seed a temp DB through `CandleCache`, then call
     `cli.main(["backtest", "--strategy", ..., "--pool", "POOL1", "--json",
     <path>])`. Copy the emitted run JSON. No network, no key, no backend edit.
   - The perp block: a `web/fixtures/enrich_perp.py` placeholder that adds
     `_proposed` positions, funding accruals, liquidations and margin states,
     using the formulas in "Placeholder formulas" below, and writes the result
     with `"_proposed": "placeholder, not engine output"`. It is deleted the day
     the engine returns these fields.
   - `indicators.json`: dump the registry (`strategy_lab.strategy.registry`) so
     the rule builder reads the same 15 specs the engine validates against.
     Never hardcode a second indicator list.
   - `universe.json`, `pools.json`, `paper-session.json`, `runs-list.json`: same
     principle, produced by the module that owns the shape.
   - Every fixture carries `"fixture": "synthetic, generated <date> by
     <script>"`. A fixture that does not say it is synthetic is a lie.
5. `web/lib/api/client.ts`: one exported function per endpoint. Reads
   `NEXT_PUBLIC_API_MODE` (`fixtures` default, `live`). Typed with the schemas,
   parsed at the boundary. Server-side only for anything that would touch
   CoinGecko, which the browser never does.

Accept: `pnpm --dir web check` green, every fixture parses against its schema,
and a test that fails when a fixture drifts from the schema.

## Placeholder formulas, for fixtures only

These are the display conventions the fixture must respect so the UI is built
against the right shape. They are not a specification for the engine, and the
engine is free to differ once it exists. If it does, the contract changes and
the fixture follows the engine, not this list.

- `notional_usd = quantity * entry_price`; `margin_usd = notional_usd /
  leverage`.
- `maintenance_margin_usd = notional_usd * maintenance_margin_rate`.
- Liquidation price, isolated long: `entry * (1 - 1/leverage +
  maintenance_margin_rate)`. Isolated short: `entry * (1 + 1/leverage -
  maintenance_margin_rate)`. Cross margin liquidation depends on account equity,
  so the fixture carries a per-bar `margin_ratio` instead of a single price.
- Funding payment per bar: `notional_usd * funding_rate_per_8h * (bar_hours / 8)`,
  signed against the position. A long pays when the rate is positive.
- `margin_ratio = equity_usd / maintenance_margin_usd`; a liquidation event
  fires on the first bar where it reaches 1.0.

## Phase 1, shell and design system

Next.js App Router, TypeScript strict with `noUncheckedIndexedAccess`, Tailwind
with the tokens in `docs/phase-3-plan.md` 1.3 as CSS variables, shadcn/ui
restyled to those tokens, TanStack Query, lightweight-charts v5 (confirm the
installed API, do not guess `addSeries`), hand-drawn SVG or Recharts for
sparklines and the histogram, `next/font` with one deliberate choice (Manrope or
Inter, state why in DECISIONS), tabular numerals on every figure.

Build: app shell (pill nav Lab / Paper / Runs / Universe, a SIMULATION badge and
a separate FUNDING MODELLED chip wherever funding appears, feed status, wallet
pill, footer with "Data by CoinGecko" and the TradingView attribution
lightweight-charts requires), then Card, KpiCard, Pill, Badge, Skeleton,
EmptyState, ErrorToast with a details drawer, Banner, StatRow, LeverageStepper.

Constraints from 6.9, all of them load bearing:

- Sentence case. No tracked all-caps eyebrows, no numbered markers.
- Radii vary with hierarchy: cards 24, nested panels 16, inputs 12, pills full.
- One accent, and only for the primary button, the active tab and the key chart
  line. Gains and losses always carry a sign or an arrow, so colour is never the
  only signal. Liquidation is a fourth semantic state, not a shade of loss: give
  it its own treatment and never rely on red alone.
- Spend boldness in exactly one place: the train versus out-of-sample panel.
  Everything else stays quiet.
- One orchestrated motion moment: the equity chart drawing in when a result
  lands. Interaction motion is fine. No fade-and-slide on every section. Honour
  `prefers-reduced-motion`.

## Phase 2, the Lab screen

This is the screen the judges judge. Order of work: ticket, then results.

Strategy ticket (right panel, bottom sheet under 1024):

- Universe selector, base timeframe chips.
- Direction: Long, Short, Both. When Both, the ticket shows two entry groups and
  labels which is which.
- Instrument: perpetual, with leverage from 1x to the cap the risk config
  returns. Show the cap, not a slider that lets a user pick an impossible value.
- Margin mode: isolated or cross, with one line on what it changes.
- Entry and exit rule groups with `all` / `any` / `not`, operand rows built from
  `indicators.json` with parameter bounds from the registry.
- Stop loss and take profit preset chips, trailing stop, max hold bars, sizing
  and risk percent.
- Funding: the model name, the rate per 8h and the interval, read-only, with a
  FUNDING MODELLED label and a link to the assumptions panel that explains it.
- Maintenance margin rate and liquidation buffer, read-only from the risk
  config.
- Validate client-side with the same messages the backend returns from
  `format_errors`, keyed by field path. Primary button reads "Run backtest".

Results (left):

- Hero equity number with a delta chip, equity area chart with crosshair
  tooltip, range pills, optional trade markers, a liquidation marker where one
  fired, and a table view toggle.
- Four KPI cards with sparklines: total return, max drawdown, profit factor,
  expected payoff. Liquidations and net funding sit beside them as secondary
  stats, because they are the two numbers that decide whether the strategy
  survived.
- SplitCompare: train, validation and out-of-sample side by side, with the
  out-of-sample evaluation count visible.
- AssumptionsPanel, which is where the entry earns trust: fee bps, flat network
  fee, slippage model, participation cap, leverage cap, maintenance margin rate,
  funding model with its rate and interval, borrow APR if a margin path is used,
  and the 1x and 2x cost sensitivity. Every funding line carries "modelled".
- PositionTable: side, entry, exit, leverage, notional, margin, liquidation
  price, distance to liquidation at entry, funding paid, PnL. Virtualized, with
  CSV export.
- LiquidationList: bar timestamp, price, maintenance margin, loss, equity after.
- RiskEventList with severity icons, including margin warning and liquidation.
- WinLossHistogram, alive versus dead pool split with the dead count at the top,
  and an Anchor on Solana button that is disabled with a plain reason until the
  wallet lane lands.

Every metric the engine computes is either rendered or explicitly marked as not
applicable. A metric silently dropped from the UI is a bug, because the track
asks whether the numbers are right and a missing number reads as a hidden one.
That applies hardest to funding: a leveraged result without its funding cost is
a wrong result.

## Phase 3, the other screens

- Runs: table (date, strategy name and version, direction, leverage, universe
  hash prefix, return, drawdown, out-of-sample return, liquidation count,
  anchored yes or no), open in Lab, export JSON and CSV, and the `reproduce`
  action with its pass or first-difference result.
- Universe: criteria that produced it, universe hash, row count, quality summary
  (gaps, flagged bars), alive versus dead counts, and when pools died. Add the
  share of pools that died while a position would have been open, because that
  is the perp story.
- Paper: session header (status, uptime, feed freshness, next-bar countdown),
  live equity, open positions with liquidation price and current margin ratio,
  event log, risk state, funding accrued so far, emergency stop behind a
  confirm, replay verification badge.
- Wallet: pill, connect flow, Sign In With Solana states (absent, connecting,
  wrong network, signature rejected, signed in), anchor states (preparing,
  signing, sent, confirmed, failed), and the `/verify/:signature` page showing
  match or mismatch. UI only, behind the same client module.

## Language and honesty, on every screen

- Simulation only, and now also: not a venue. No implied listing, no exchange
  chrome. Never buy, sell, deposit, order, execute. Primary buttons say "Run
  backtest" and "Start paper session". The SIMULATION badge is visible on every
  screen, including error and empty states.
- Funding is modelled. Every screen, export and README line that shows funding
  says so, next to the number, not in a footnote.
- Every figure traces to a fixture or a response field. No decorative numbers,
  no lorem ipsum, no invented pool names, no placeholder avatars, no emoji as
  icons.
- UK English, plain sentences, no em dashes.
- Low-confidence and withheld-value states are shown, not hidden: under 30
  trades, a null profit factor with its note, ambiguous bars, forced exits, a
  strategy that never used its leverage.
- No CoinGecko key, host or call in the browser. No `NEXT_PUBLIC_` secret.

## Verification, required before you say a screen is done

- `pnpm --dir web check`: `tsc --noEmit`, eslint, vitest, `next build`.
- Playwright MCP pass on each screen you touched: navigate, click, type, read
  state back with a snapshot, then check console messages and network requests.
  A console error or a failed request you introduced fails the review.
- Widths 1440, 1024, 820, 768, 390, plus 320 for overflow. Ticket becomes a
  bottom sheet under 1024, KPI cards 2x2, nav becomes bottom tabs.
- States exercised, not assumed: no runs yet, loading skeletons at final size,
  error toast with details, stale feed banner, halted and killed banners naming
  the rule, observed value and limit, null profit factor, low confidence, a
  leveraged short that survives, a leveraged long that liquidates, cross versus
  isolated, leverage above the cap refused with the reason, and a strategy with
  zero liquidations where the panel says so rather than showing an empty box.
- Keyboard reachable, visible focus ring in the accent colour, 44px targets,
  one heading level at a time, dark mode intact, reduced motion respected.
- Screenshots to `web/screenshots/<screen>-<width>.png`, two to four of them
  good enough for the README, and say plainly which screens you did not verify
  in a browser and why.

## Before you code, state the direction

Three lines: who the screen is for, what it must make obvious, and the one
deliberate design decision that carries it. Then build. Do not ask permission
for anything that is not security or budget critical. Log the choice in
DECISIONS and move on.

## Report at the end

- What exists and what is stubbed, per screen, with the fixture that backs it and
  which numbers are `_proposed`.
- The contract diff, copied from `web/BACKEND-REQUESTS.md`, ordered by what
  blocks the most screens.
- Verification evidence: the check output, the widths driven, the states
  exercised, the screenshots.
- Commit subjects and hashes, and anything left uncommitted with the reason.

---

## Backend work this implies

Not yours to do, but worth knowing so the contract you write is buildable. Give
this section to the backend session with the contract file.

Ordered by dependency, because each one blocks the next:

1. `strategy/schema.py`: `direction` (long, short, both) and a second entry group
   when both. Hashed into `strategy_hash`, so it is a DSL version bump.
2. `risk/config.py`: `max_leverage`, `maintenance_margin_rate`,
   `liquidation_buffer`, `funding_model`, `funding_rate_per_8h`, `borrow_apr`.
   All hashed, so a changed funding assumption is visible when a result moves.
3. `risk/sizing.py`: notional from margin times leverage, and the liquidation
   price beside the stop. Sizing stays the only place that does this arithmetic.
4. `engine/costs.py`: funding accrual on closed bars, perp taker fees, and the
   rule that funding is charged on notional and never on margin.
5. `engine/loop.py`: short entries, signed PnL, per-bar margin ratio, the
   liquidation check before the next bar's entry, and a liquidation that closes
   at the maintenance price rather than the stop.
6. `engine/metrics.py`: `net_funding_usd`, `funding_cost_bps`, `liquidation_count`,
   `min_margin_ratio`, `max_leverage_used`, `time_in_liquidation_risk`,
   `short_attribution`. `result_hash` must cover liquidations and funding
   accruals, or a replay can pass while the cost of carry changed.
7. `engine/allocator` and portfolio heat: heat is now notional times distance to
   liquidation, not distance to stop, and a portfolio can be liquidated by one
   correlated move. This is the part most likely to be got wrong.
8. Docs: rulebook sections 4, 5 and 14, research framework invariants, and the
   `AGENTS.md` sections listed above.

Two invariants worth writing into a test before the code exists, because both
are silent when broken:

- Funding is charged on closed bars only, and the sum of accruals equals the
  difference between gross and net PnL for every run.
- A liquidation can never be avoided by a stop that fills better than the
  maintenance price, and the count is reported even when it is zero.
