# Product UX audit and information architecture

Evidence basis: route/component/contract code read 24 Dec 2026 plus browser
records of 15 to 16 Dec 2026 (47-case audit suite; performance pass).
No fresh browser pass was run for this audit; no UI was changed. Findings
about current screens therefore carry the December browser evidence and
today's code. Accessibility statements are limited to what code shows
(labels, focus handling patterns); a full WCAG pass is an M3 acceptance item.

## Route inventory today

Workspace: `/lab`, `/runs`, `/runs/[id]/research`, `/runs/[id]/replay`,
`/strategies`, `/strategies/new`, `/universe`, `/markets`, `/reports`,
`/settings`, `/synthetic`, `/verify/[signature]`. Plus 11 marketing pages
under `(marketing)` that set product tone before sign-in.

Primary navigation (`web/components/shell/sidebar.tsx:37`): Lab, Runs,
Strategies, Universe, Reports, Settings. `/markets` is **not** in primary
navigation; the top bar carries only Lab (`top-bar.tsx:10`). There are two
discovery surfaces (Universe for pools, Markets for catalogue assets) and
two more inside Lab (pool history form, asset history form, each with its
own selector). One job, four doors.

## Why it feels overwhelming (findings)

1. **Competing primary actions.** Lab simultaneously offers guided ticket,
   visual builder, pool history, asset history, market selection and run
   review. The ticket is a fixed EMA/RSI/ATR template (`ticket.ts:92`)
   while the builder edits the full DSL; users must guess which is "the"
   strategy editor. New users meet margin/leverage controls (default ticket
   is margin 3x, `ticket.ts:39`) before they have run anything long-only.
2. **Direction stated five ways.** Ticket draft enum includes `short`;
   builder schema allows `long|both`; projection derives both/long;
   contract validates `short` needing `shortEntry`; manifest derives from
   risk config. The displayed choice can differ from the executed one
   (ticket "short" emits both entries, `ticket.ts:93`).
3. **Eligibility learned by refusal.** Whether an asset supports 15m bars,
   volume rules, shorts or mixed portfolios is discovered at submission as
   422s. Search results carry one blanket `chart_only` flag. Disabled
   controls lack derivations ("requires hourly native bars; this dataset is
   daily").
4. **Run lifecycle split three ways.** Runs list, Reports, and per-run
   research/replay pages overlap. A user finishing a backtest must know
   which surface owns trades, splits and evidence. Replay (recorded
   evidence) and Research (run detail) are conceptually separable, but the
   naming buries that: "Reports" vs "research" page vs Lab results tabs.
5. **Pool vocabulary leaks.** `pool_ids`, `coin:`, "Universe", "pool
   history" appear in asset flows. Terminology (pool/market/asset/
   instrument/universe) is used interchangeably across screens.
6. **Onboarding assumes the answer.** Quick guide exists (good), but the
   default path starts from a chosen pool and a margin ticket, not from
   "find a market and look at it". Short-term and long-term research are
   not framed: base timeframe is fixed 15m in the ticket, asset mode locks
   native 1h/1d without explaining the trade-off against pool 15m.
7. **Mobile and load states** were the December fixes (skeletons PERF-01,
   390px checks clean); residual risk is interaction complexity under the
   ticket sheet, not layout overflow. Unverified fresh this audit.

## Ideal journey mapped to surfaces

Discover → inspect coverage → chart analysis → build (direction first) →
validate dataset → backtest → analyse splits/trades/risk → iterate →
forward paper when a feed supports the instrument.

Guided for newcomers: Discover defaults, Explore chart, ticket presets with
capability-filtered choices, one next-action button per step, plain-language
refusals with the fixing action. Skippable for experts: direct URL/ID entry,
builder-first entry, keyboard flows, saved drafts. Progressively disclosed:
cost model internals, margin/borrow terms, stops variants, DSL JSON,
manifest hashes, paper internals.

## Modes verdict: Explore / Research / Trading

Valid as **task modes inside Lab**, invalid as three new top-level nav
items. Top-level modes would fork shell, auth, dataset context and run
history for no user gain, and "Trading" does not exist yet (no live feed or
execution), so a Trading nav entry would promise a capability the product
must not imply. Implement as a mode switch within Lab sharing one chart,
one instrument context and one dataset fingerprint:

- **Explore**: chart, coverage, indicators, causal overlays. No run controls.
- **Research**: rule building, direction, dataset validation, backtest,
  splits, costs, risk events, anchor. (Today's Lab minus duplicate forms.)
- **Forward**: paper sessions for instruments whose feed capability is
  verified. Absent (explained, not stubbed) until paper gates pass.

## Proposed information architecture

Navigation (six items, no growth): **Discover, Lab, Runs, Strategies,
Reports, Settings**. Universe and Markets merge into Discover;
`/universe` and `/markets` become redirects preserving deep links.

| Surface | Responsibility | Explicitly not |
|---|---|---|
| Discover | Capability-aware search across coins, pools, chart-only stocks/forex. Filters: asset class, backtestable at interval, volume available, short model. Each hit states the four capability facts with coverage dates | Running strategies; implying history from identity |
| Lab (Explore/Research) | One instrument context: chart + coverage + overlays (Explore); direction-first builder or ticket, dataset validation panel, run, splits/trades/risk/costs (Research) | Duplicate pool/asset forms; eligibility surprises |
| Runs | Run registry: status, instrument, direction, costs, splits summary, reproduce, export, replay entry | Strategy editing |
| Strategies | Saved documents with schema version, edit via builder, duplicate, archive | Execution |
| Reports | Run detail destination (today's per-run research content): trades, histogram, risk events, assumptions, anchor and verify | A second list competing with Runs |
| Settings | Account, access tier/quota, preferences, wallet | Product content |

Screen rules: one primary action per state; every disabled control carries
its derivation in text; capability badges derive from M1 dataset coverage;
synthetic data labelled at point of use; Simulation badge persistent;
numbers only from runs/feeds; `Data by CoinGecko` attribution retained.

## Interaction principles

- Eligibility at search time, never refusal at submit for predictable facts.
- Direction is a first-class choice made once, honoured everywhere
  (schema v2), with account-model consequences explained inline.
- Timeframe choices derive from verified native coverage; display, signal
  and dataset intervals labelled separately, resampling explained.
- Destructive or losing edits (discard draft, archive strategy) confirm;
  valid edits survive stepping back (existing builder behaviour, keep).
- Loading skeletons match final geometry; errors name the field, the
  observed value and the next step (pattern already used in risk events).
