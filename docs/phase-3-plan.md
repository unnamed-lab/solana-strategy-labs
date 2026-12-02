# Solana Strategy Lab: Phase 3 Plan

Dashboard, paper-trading loop, wallet connect, and the Analytics kickoff. Core window Dec 10-12, submission assembly Dec 13-14, buffer Dec 15. Written Dec 2, 2026. Companion to the Phase 1-2 groundwork.

## 0. Goals and definition of done

By the end of Dec 12 a judge should be able to do all of this from the README:

1. Build a rule set in the UI, run it on a universe that includes dead pools, and see train, validation and out-of-sample results side by side, with fees, slippage and risk events shown next to every number.
2. Start a paper session that runs 24/7 on live Solana pool data through the same engine as the backtester, and see a replay check proving the backtester reproduces the paper results.
3. Connect a Solana wallet, sign in, save strategies, and anchor a run's result hash onchain, then confirm it on a public verify page.
4. Use a clean, consistent dashboard that makes the numbers and the risk obvious.

Priorities: P0 must ship, P1 should ship, P2 only if ahead. Section 9 has the cut order.

Assumed done from Phase 1-2: pure engine, rule DSL, risk engine, run registry, data package. If the engine is still one runBacktest loop, the first Phase 3 task is the step API in 3.2.

## 1. UI concept

### 1.1 What we take from the two references

From the green wallet dashboard:

- A hero number with a delta chip above a large area chart, with a crosshair tooltip and a range selector.
- A Position size calculator card (funds, entry, stop and risk % in; units and amount at risk out). We reuse it as a Risk calculator that calls the same sizing function as the engine.
- Compact list cards (events, markets) with small icons and right-aligned numbers.
- A session clock card. We reuse it as the paper session clock: next 15m bar closes in 4m 12s, feed last updated 3s ago.
- One lime accent for the primary button and active states.

From the purple trading terminal:

- A top bar with pill navigation and the wallet address as a pill on the right.
- Timeframe pills above the chart, and a candlestick view.
- A right-hand ticket panel with preset chips (stop loss, take profit) and an execution details list (spread, slippage, fees, daily limit). We reuse it as the strategy ticket and the cost assumptions list.
- A row of four small KPI cards with sparklines under the chart.

### 1.2 What we deliberately do not copy

- No leverage slider, no Buy and Sell tabs, no Place Buy, no Deposit, no promo card, no borrow fee. The product is long-only, spot and simulated.
- A SIMULATION badge stays visible on every screen. Primary buttons say Run backtest and Start paper session. Nothing should read as live trading.
- No decorative numbers. Every figure on screen comes from a run or a feed.

### 1.3 Design tokens

Dark green base, one accent, semantic colors for up, down, warning and paper mode.

```css
:root {
  --bg: #06110C;           /* app background */
  --surface: #0B1A13;      /* cards */
  --surface-2: #112419;    /* inputs, nested panels */
  --border: rgba(255,255,255,0.07);
  --text: #E9F4EC;
  --muted: #7F968A;
  --accent: #B8F34B;       /* primary button, active tab, key chart line */
  --accent-ink: #0B1405;   /* text on accent */
  --pos: #5EE08A;
  --neg: #FF6B7D;
  --warn: #F6C453;
  --info: #7FA8FF;         /* SIMULATION and PAPER badges */
  --glow: radial-gradient(60% 50% at 50% 0%, rgba(184,243,75,0.14), transparent 70%);
  --radius-card: 24px;
  --radius-input: 12px;
  --radius-pill: 999px;
}
```

Rules:

- Accent is only for the primary button, the active tab and the key chart line. Gains and losses use pos and neg, always with a sign or arrow, so color is never the only signal.
- Cards: 24px radius, 1px border, a faint top glow, 24px padding, 16px gap on a 12-column grid.
- Type: Inter or Manrope through next/font. Hero number 40-48px semibold, card titles 16-18px, labels 12-13px muted, tabular numbers on every figure.
- Motion: chart draw-in about 500ms, number count-up when a new result lands, skeleton shimmer while loading, and respect prefers-reduced-motion.
- Check text contrast is at least 4.5:1, especially muted text on surface.

### 1.4 Desktop layout (about 1440 wide)

```
+--------------------------------------------------------------------------------+
| Logo   [Lab] Paper Runs Universe        [SIMULATION] [Feed live 3s] [0xBw..1248]  |
+---------------------------------------------------------------+----------------+
| Equity  $10,420  +4.2%        [1h 4h 1D 1W]  [Equity|Price]   | STRATEGY TICKET |
|                                                               | Universe  v     |
|        equity area chart, crosshair tooltip,                  | Base TF chips   |
|        optional trade markers                                 | Entry rules     |
|                                                               | Exit rules      |
+---------------+---------------+---------------+---------------+ Stop loss chips |
| Total return  | Max drawdown  | Profit factor | Exp. payoff   | Take profit     |
| sparkline     | sparkline     | sparkline     | sparkline     | Risk % / trade  |
+---------------+---------------+---------------+---------------+ [Run backtest]  |
| Train | Validation | OOS (side by side)  | Risk events       | ASSUMPTIONS     |
+--------------------------+----------------+-------------------+ Fee bps         |
| Trades table             | Win/loss hist  | Pools: alive/dead | Slippage model  |
+--------------------------+----------------+-------------------+ Participation   |
                                                                | Daily limit     |
```

### 1.5 Screens

- **Lab (home):** the strategy ticket on the right, results on the left. After a run: KPI cards, equity chart, train/validation/OOS comparison, risk events, trades, win/loss histogram, alive vs dead pool split, and an Anchor on Solana button.
- **Paper:** session header (status, uptime, feed freshness, next-bar countdown), live equity, open positions, event log, risk state, a red Emergency stop button, and the replay verification badge.
- **Runs:** testing history table (date, strategy name and version, universe, return, drawdown, OOS return, anchored yes/no). Click to open in Lab. Export JSON and CSV per run.
- **Universe:** the pool universe with quality summary (rows, gaps, flagged bars), alive vs dead counts, and a small chart of when pools died.

### 1.6 Components

KpiCard (value, delta, sparkline), EquityChart, PriceChart with entry and exit markers, SplitCompare, AssumptionsPanel, RiskEventList (icon by severity), TradeTable (virtualized), WinLossHistogram, PoolList, SessionClock, RiskCalculator, StrategyTicket (rule builder from Phase 2, restyled), WalletPill, StatusChips, Toasts, Banners.

### 1.7 States

- Loading: skeletons that match final card sizes, no spinners over empty cards.
- Empty: one line explaining what is missing and one button (for example No runs yet: Run backtest).
- Error: toast with a plain message and a details drawer. Rate limit errors show the retry countdown.
- Stale feed: warning banner when the last bar is older than 2x the base timeframe. The session keeps its state but takes no new decisions on stale data.
- Halted or killed: banner naming the rule that tripped, the observed value and the limit.

### 1.8 Responsive and accessibility

- Under 1024px the ticket becomes a bottom sheet. KPI cards go 2x2. The nav becomes bottom tabs.
- Keyboard reachable controls, visible focus ring in the accent color, chart summaries available as text for screen readers, and a table view toggle for the equity data.

### 1.9 Attribution

Show Data by CoinGecko with a link in the footer and in any exported report, following the attribution guide (confirm the exact wording or logo it requires). Keep the TradingView attribution that lightweight-charts shows by default (check its license notice).

## 2. Frontend architecture

- Next.js App Router, TypeScript, Tailwind with the tokens above as CSS variables, shadcn/ui components restyled to the tokens, lightweight-charts for equity and candles (v5 API: addSeries with AreaSeries and CandlestickSeries, and series markers for trades; confirm against the installed version), Recharts or hand-drawn SVG for the histogram and sparklines, TanStack Query for fetching and polling.
- All CoinGecko calls happen server-side. The browser never sees the API key.
- Chart data over about 5,000 points is downsampled server-side (min/max bucketing) so peaks and troughs survive.
- Internal API, all JSON:
  - POST /api/runs (config) returns a runId immediately. GET /api/runs/:id/status for progress. GET /api/runs/:id for the manifest and segment stats, plus /trades, /equity and /risk-events. POST /api/runs/:id/reproduce. GET /api/runs/:id/export?format=csv or json.
  - GET /api/universes, GET /api/pools/:id/candles?tf=
  - POST /api/paper/sessions, GET /api/paper/sessions/:id, GET /events, POST /pause, /resume, /kill, POST /verify
  - POST /api/auth/nonce, POST /api/auth/verify, POST /api/auth/logout, GET and PUT /api/me/strategies
  - POST /api/anchor/prepare, POST /api/anchor/confirm, GET /api/verify/:signature
- Backtests run in a worker thread or child process so a long run never blocks the web server.

## 3. Paper-trading loop

### 3.1 Principles

1. Same engine, same code path. Paper mode is the backtester fed live closed bars, nothing else.
2. Closed bars only. A forming candle never triggers a decision.
3. Idempotent and restart-safe. Running a tick twice changes nothing, and a restart catches up on missed bars.
4. The same risk engine runs, with the same event log.

### 3.2 Engine step API

Refactor so the backtest is a fold over a step function.

```ts
interface EngineState {
  account: Account; positions: Position[]; pending: Order[];
  risk: RiskState; lastTs: Record<string, number>;
}
interface BarEvent { poolId: string; tf: Tf; candle: Candle }   // closed bars only

function step(cfg: EngineConfig, state: EngineState, bars: BarEvent[]): {
  state: EngineState; fills: Fill[]; trades: Trade[];
  riskEvents: RiskEvent[]; equity: EquityPoint;
}
// backtest: fold step over the merged timeline
// paper: fold step over live closed bars, state persisted after each tick
```

Indicators: keep the full in-memory series per pool (bounded, for example 5,000 bars), append the new bar and recompute from the whole series. Never recompute from a short rolling window: recursive indicators (EMA, Wilder RSI and ATR) would drift from the backtester's values.

### 3.3 Data feed

✅ Verified from the CoinGecko WebSocket docs:

- Endpoint wss://stream.coingecko.com/v1, key as a query param (x\_cg\_pro\_api\_key) or as the x-cg-pro-api-key header.
- Channel OnchainOHLCV: subscribe to the channel, then send a message with action set\_pools, a network\_id:pool\_addresses list (for example solana:\<pool address>), an interval and a token side (base or quote).
- Updates arrive as fast as every second on active pools. Each update has o, h, l, c, v and t, where t is the candle open time in UNIX seconds. This also confirms open-time timestamps for the WebSocket.
- Your subscription quota counts unique streams.

⚠️ Verify: the exact interval list (the docs I found differ slightly: one lists 1s, 1m, 5m, 15m, 1h, 2h, 4h, 8h, 12h, 1d), the stream quota number, and whether REST candle timestamps also mean open time.

Design:

- REST is the source of truth for decisions. At each bar close, fetch the latest few candles for the pool with the pool OHLCV endpoint and feed only candles that are closed. Closed means ts + timeframe + 15s settle delay <= now.
- WebSocket is for the live feel (P1): last price, the forming candle on the chart, and mark-to-market between bars. It never feeds the engine.
- If a pool has no trades in an interval, REST returns no candle. Treat it as a gap, exactly as the backtester does.

### 3.4 Tick algorithm (idempotent)

1. Take a lock (single worker process; skip the tick if the previous one is still running).
2. For each RUNNING session and each watchlist pool, compute the expected closed bars since last\_ts.
3. If any are due, fetch candles (limit = missing + 2, before\_timestamp = now), sort ascending, drop the forming candle, drop anything already stored.
4. Insert new bars into paper\_bars (primary key session, pool, tf, ts, so duplicates are impossible).
5. Group new bars by timestamp, call step in timestamp order inside one database transaction together with the state write.
6. Write events, update last\_tick\_at, count API calls. On any error, roll back and record last\_error; the next tick retries.

Run a tick every 10 seconds. Only pools with a bar due make REST calls, so the load is small: 20 pools on 5m bars is about 240 calls per hour.

### 3.5 Persistence

- paper\_sessions(id, owner, strategy\_json, strategy\_hash, watchlist\_json, risk\_json, costs\_json, status, state\_json, started\_at, last\_tick\_at, last\_error)
- paper\_bars(session\_id, pool\_id, tf, ts, o, h, l, c, v, source) including the backfill rows used to warm up indicators
- paper\_events(session\_id, ts, kind, payload\_json) with kinds fill, trade, riskEvent, statusChange, error
- paper\_equity(session\_id, ts, equity)

Start-up: backfill enough history for the longest indicator (plus a margin) from REST, store it as paper\_bars with source=backfill, then begin live.

### 3.6 Risk and emergency stop

- The same risk config as backtests. Daily limit resets at the UTC day open.
- The Emergency stop button sets the session to KILLED. Open positions are flattened at the next bar open with the normal cost model, and the event is logged. Pause stops new entries but keeps managing stops.
- Max drawdown and max simulated loss trip KILLED automatically.

### 3.7 Replay verification (the strongest honesty signal)

POST /api/paper/sessions/:id/verify re-runs runBacktest over the stored paper\_bars with the session's config and starting state, then compares the trade hash and the equity hash with what the live session produced. The UI shows a badge: Replay verified (N bars, M trades), or a mismatch with the first differing event. Anything other than an exact match is a bug.

### 3.8 Failure handling

- WebSocket drop: reconnect with exponential backoff, resubscribe, show a feed warning. The engine is unaffected because it reads REST.
- REST 429 or 5xx: back off, retry next tick, show the retry countdown. Never skip a bar silently; the catch-up fetch fills it.
- Stale data: when the newest bar is older than 2x the base timeframe, show the banner and take no new entries.
- Worker restart: resume from state\_json, catch up on missed bars in order.
- API budget guard: a global counter against the 500k call quota. At 80% of budget, pause backfills and new universe fetches and serve cached data.

### 3.9 Hosting for 24/7

Paper trading needs a long-running process, so use one small always-on service that runs the Next.js server and the worker, with SQLite on a persistent volume (Railway, Fly or a VPS). Serverless cron is a poor fit: confirm the cron frequency your plan allows before relying on it (some free tiers allow only daily runs).

The complimentary key expires Dec 31. Keep the hosted demo useful afterwards by serving stored runs and a recorded paper session, and say so in the README.

### 3.10 Watchlist

Paper watchlist is up to 20 pools, chosen by the user or by the strategy's universe filters (DEX, minimum liquidity) applied to currently active pools. The cap protects the WebSocket stream quota and the call budget.

## 4. Wallet connect and Solana

### 4.1 What Solana does in this project

1. Solana pool data from CoinGecko's onchain endpoints drives the universe, the backtests and the paper feed.
2. Wallet sign-in (no fee) ties saved strategies and runs to a wallet.
3. Onchain anchoring: a transaction that writes a hash of a run's result, so the result cannot be quietly changed afterwards. This is the signed-transaction touchpoint, and it fits this track's question: are the numbers right?

### 4.2 Stack

- @solana/wallet-adapter-react with Wallet Standard auto-detection (Phantom, Solflare, Backpack and others register themselves). Custom-styled WalletPill and connect modal to match the tokens, rather than the default purple modal.
- @solana/web3.js (check which version the adapter packages require) and @solana/spl-memo. Server verifies signatures with tweetnacl or the equivalent.
- RPC: env SOLANA\_RPC\_URL. Devnet public RPC is fine for the demo; use a provider key for anything heavier.

### 4.3 Sign-in flow (Sign In With Solana)

1. Client calls POST /api/auth/nonce. Server stores a single-use nonce with a 5-minute expiry.
2. Client builds the sign-in message (domain, address, statement, nonce, issued-at, expiration) and asks the wallet to sign it. No transaction, no fee.
3. Client posts the message and signature to /api/auth/verify. Server checks the ed25519 signature, the domain, the nonce (then burns it) and the expiry.
4. Server sets an httpOnly, SameSite cookie holding the wallet address. Everything saved is keyed to that address.
5. Without a wallet the app still works in anonymous mode, with runs kept in local session storage on the server side for that browser only.

### 4.4 Anchoring a run

On a finished run, the Anchor on Solana button:

1. POST /api/anchor/prepare returns a short memo string: prefix, runId prefix and the first 32 hex characters of the canonical result hash (hash of the manifest, segment stats and trade list). Keep it well under 100 bytes.
2. The client builds a transaction with one SPL Memo instruction (Memo program v2, confirm the program ID in the SPL Memo docs) with the connected wallet as signer, asks the wallet to sign and send, and waits for confirmation.
3. POST /api/anchor/confirm stores the signature on the run. The Runs table shows an Anchored badge with an explorer link.
4. The public verify page /verify/:signature fetches the transaction from RPC, extracts the memo, recomputes the hash from the stored run and shows match or mismatch.

Default network is devnet (no cost, easy for judges), with a switch to mainnet. The fee is a few thousandths of a cent worth of SOL.

Stretch (P2): an Anchor program that stores the same hash plus run counts in a PDA per wallet and run, instead of a memo. Only if everything else is done.

### 4.5 Security

- Nonces are single-use and expire. The signed message must name your domain. Reject anything else.
- Cookies are httpOnly and SameSite. No secrets in the client bundle. Only .env.example is committed.
- Rate limit run creation per wallet and per IP, and cap universe size per request, so the hosted demo cannot burn the API quota.
- Users can only read and delete their own saved strategies and runs.

## 5. Day-by-day plan (Dec 10-14)

Each day ends with its acceptance check passing. Sizes: S under 2h, M half a day, L a full day.

**Dec 10: paper loop**

- Engine step API and parity with runBacktest (M, P0)
- Session store, backfill, tick worker, closed-bar ingest, risk and kill switch (L, P0)
- Replay verify endpoint (S, P0)
- Paper screen skeleton on the shared components (M, P0)
- WebSocket live price and forming candle (M, P1)
- Accept: start a session on 3 pools with 5m bars, restart the worker mid-run, no duplicate bars after catch-up, and verify returns an exact match.

**Dec 11: dashboard**

- Tokens, layout shell, top bar, status chips (S, P0)
- Lab screen to the reference look: KPI cards with sparklines, equity chart with crosshair tooltip, trade markers, SplitCompare, AssumptionsPanel, RiskEventList, histogram, PoolList (L, P0)
- Runs history with export, Universe screen (M, P0)
- Empty, error, stale and halted states, toasts (S, P0)
- Mobile layout pass (S, P1)
- Accept: a clean run-through from empty app to results, 2-4 screenshots captured at 1440 and 390 widths.

**Dec 12: wallet, then Analytics start**

- Wallet connect, SIWS sign-in, saved strategies (M, P0)
- Anchor and verify page on devnet (M, P0)
- Analytics repo scaffold, data package copied in, cohort fetch script (M, P0)
- Accept: sign in, save a strategy, anchor a run, open the verify page and see a match.

**Dec 13: finish Analytics, polish Trading**

- Analytics survival computation and dashboard (L, P0, see section 7)
- Trading bug fixes, deploy, record GIFs, README draft (M)

**Dec 14: ship**

- Demo videos for both, README polish, attribution check, secrets check, submit both entries.

**Dec 15:** buffer only. The build window closes Dec 15 but the exact cutoff time was not on the listing pages, so confirm it on the Submit button.

## 6. Test plan

Paper loop:

1. Closed-bar filter: a forming candle never reaches step.
2. Idempotent tick: run it twice, no new rows, no state change.
3. Restart catch-up with a mocked API that returns missed bars: state equals an uninterrupted run.
4. Gap handling: a missing interval is a gap, not a fabricated bar.
5. Kill switch flattens at the next bar open and logs the event.
6. Replay parity on a recorded fixture session: exact hash match.
7. WebSocket reconnect (mocked): engine unaffected.

Wallet:

8. SIWS verification: wrong domain, expired nonce, replayed nonce and tampered signature are all rejected.
9. Anchor hash is deterministic: the same run always produces the same memo.
10. Verify page returns mismatch if the stored run is altered.

UI:

11. Playwright smoke path: open, build a rule, run, see KPI cards, OOS and risk events; start and stop a paper session; connect a mock wallet.
12. Screenshot baselines per screen at 1440 and 390 widths.

## 7. Analytics kickoff (separate project, separate repo)

Rule: one project per track. This must be a different product, with its own repo, README and demo. Sharing the data package is fine; reskinning the strategy lab is not.

**Product:** Launchpad survival study. Follow Solana tokens from launch and show how many still have real trading activity after 1, 7 and 30 days, by launchpad or DEX, as a live dashboard with an auto-written weekly note.

**Core question:** of the tokens launched in a given week, what share is still alive after 7 and 30 days, and which launch venues keep more of them alive?

**Definition of alive (state it on screen):** 24h volume above a threshold (default $1,000) at day N, computed from pool OHLCV. Historical liquidity is not in OHLCV, so volume is the honest basis. Thresholds are adjustable in the UI.

**Data:** pool discovery by creation time (the listing points to the megafilter endpoint, ⚠️ confirm its filters), pool OHLCV for activity after launch, and the shared data package for fetching, caching and paging.

**Views:**

- Survival curve: percent alive against days since launch, one line per launchpad or DEX.
- Cohort table: weekly cohorts, count launched, percent alive at 1, 7 and 30 days.
- Headline cards: median lifespan, percent dead within 24 hours, best and worst venue.
- Weekly note generated from the numbers with templates, so it can never state something the data does not show.

**Dec 12:** scaffold, cohort fetch, alive computation on a small cohort. **Dec 13:** full cohort run cached to JSON, survival curve, cohort table, headline cards, note, deploy. A static site with cached data is allowed. **Dec 14:** README, 3-minute video, submit.

Solana touchpoint: Solana onchain pool data is the substance. A wallet-connect feature is optional polish.

## 8. Submission documents

Both entries need a live demo link, a public repo, a video of up to 3 minutes and a README with the sections below.

**README outline (Trading entry):**

1. One-line pitch and a SIMULATION ONLY notice
2. 2-4 screenshots or GIFs
3. Features
4. How CoinGecko API is used (pool OHLCV REST for backtests and paper bars, pool discovery for the universe, OnchainOHLCV WebSocket for the live view)
5. How Solana is used (pool data, wallet sign-in, onchain run anchoring)
6. Setup: requirements, .env.example, pnpm install, pnpm seed, pnpm dev, pnpm test
7. Architecture in one diagram
8. Methodology and honesty: no-lookahead rules, cost model, survivorship, out-of-sample, known limits
9. Reproduce a run: pnpm cli reproduce \<runId>
10. Attribution, license and not-financial-advice disclaimer
11. A line stating all code was written from Dec 1

**Demo video script (about 2:55):**

- 0:00 The problem: backtests that hide dead pools, costs and risk
- 0:20 Universe with alive and dead pools, why that matters
- 0:45 Build a rule set in the ticket, run it
- 1:15 Results: train and out-of-sample side by side, the assumptions panel, cost sensitivity
- 1:45 Risk events and what tripped
- 2:05 Paper session: live clock, positions, replay verified badge
- 2:30 Connect wallet, anchor the run, open the verify page
- 2:50 Close and the repo link

Analytics video: question, definition of alive, survival curve, cohort table, the weekly note, where the data comes from.

**Build in public:** one post each on Dec 10 (paper loop and replay check), Dec 11 (dashboard), Dec 12 (onchain anchor), tagging @coingecko\_api and @superteam.

**Pre-submit checklist:** no keys in the repo or git history, .env.example present, attribution visible on every screen that shows data and in exports, README sections complete, demo link works in a private window, video viewable by anyone with the link.

## 9. Risks and cut list

Three days for paper trading, the full dashboard, wallet and an Analytics start is tight. If time runs short, cut in this order:

1. WebSocket live ticks (REST-only paper loop still works)
2. Anchor program stretch
3. Universe screen becomes a card on the Lab screen
4. Mobile bottom sheet
5. Analytics weekly note
6. The Analytics entry itself, rather than weakening the Trading entry

Never cut: the replay verification badge, the risk event log, the assumptions panel, out-of-sample side by side, and either wallet sign-in or anchoring.

Other risks:

- The CMC deadline falls on Dec 9, the day before this phase. Protect Dec 10 by not letting CMC work spill past Dec 9.
- Illiquid pools produce sparse bars. The gap rules and stale-feed banner must be tested on real long-tail pools, not only on majors.
- Wallet extensions behave differently on mobile browsers. Test desktop first and mark mobile wallet support as best effort.

## 10. Decisions to confirm

1. Theme: green (default, from the first reference) or purple (second reference).
2. Hosting for the always-on worker: Railway, Fly or a VPS.
3. Anchor network for the demo: devnet (assumed) or mainnet.
4. RPC provider for verification.
5. Paper base timeframe (5m assumed) and watchlist size (20 assumed).
6. Analytics alive threshold (volume of $1,000 per 24h assumed) and the cohort window.
