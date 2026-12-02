# Solana Strategy Lab — Hackathon Build Document
### Superteam × CoinGecko "Long Tail" Hackathon — Track 1: Trading & Financial Markets

- **Build window:** 2 Dec – submission deadline (winners announced 22 Dec 2026)
- **API access:** claim complimentary Analyst plan key via the access form **before 12 Dec 23:59 UTC** (500k calls, 500 RPM, WebSocket, onchain megafilter; valid until 31 Dec)
- **Eligibility constraints that shaped every decision:**
  - CoinGecko API must be *core* to the product
  - Meaningful Solana integration required (onchain data, wallet, program, or payments)
  - Paper trading is explicitly fine; no live execution needed
  - One project, one track; must be built during the hackathon
  - Never commit API keys; no fabricated results

---

## 1. Product definition

### 1.1 One-line pitch
A survivorship-bias-free strategy lab for Solana: define a trading setup in plain rules, backtest it against every pool CoinGecko has ever tracked — including pools that died — with fees, slippage and hard risk limits shown next to every number, then run it 24/7 as a paper-traded bot.

### 1.2 The problem (for README and demo)
Retail strategy builders backtest on the coins that survived. Every backtester defaults to BTC/SOL/ETH — assets that made it. The long tail of Solana (51M+ onchain tokens, 2,000+ DEXes) is where strategies actually break: rugs, dead pools, liquidity evaporation. CoinGecko keeps the history of the dead ones. A strategy that looks great on SOL/USDC can be catastrophic on a memecoin that lost 99% of liquidity in 48 hours — and you will never see that if your data only includes survivors.

### 1.3 Target user
A retail trader / small fund operator on Solana who has a setup (e.g. "EMA cross on 1h + RSI reset on 15m + volume spike") and wants to know: *does this actually work, on which pools, at what cost, and where does it blow up?*

### 1.4 What judges see (mapping to judging criteria)

| Judge criterion | Where it lands in the product |
|---|---|
| Usefulness | Real user (above); demo shows a setup validated on 200+ pools incl. dead ones |
| CoinGecko data at work | OHLCV, pool data, megafilter, trending, WebSocket are the *input* of everything |
| Execution | Judge runs it from README in <10 min with their own key |
| Solana integration | Wallet-connect sign-in + onchain paper-trade journal (PDA) |
| Design and demo | 3-minute story: build setup → backtest incl. dead pools → risk limits → paper trade |
| Track lens: "are the numbers right, is the risk visible?" | Fees/slippage next to every result; full risk panel; reproducible runs |

---

## 2. System architecture

### 2.1 High-level diagram

```
                        ┌─────────────────────────────┐
                        │      CoinGecko API           │
                        │  REST (OHLCV, pools, mega)   │
                        │  WebSocket (live prices)     │
                        └──────────────┬───────────────┘
                                       │
                              fetch / streaming
                                       │
                        ┌──────────────▼───────────────┐
                        │      Data Layer (Python)     │
                        │  ingestors + cache (SQLite/  │
                        │  DuckDB) + data validation   │
                        └──────────────┬───────────────┘
                                       │ validated OHLCV / pool meta
        ┌──────────────────────────────┼──────────────────────────────┐
        │                              │                              │
┌───────▼────────┐          ┌──────────▼─────────┐          ┌─────────▼────────┐
│ Strategy DSL    │          │  Backtest Engine    │          │ Paper Trading    │
│ (rule compiler) │─────────▶│  (event-driven,     │          │ Engine (24/7)    │
│                 │  config  │  vectorized loops)  │          │ live WS signals  │
└───────────────┬─┘          └──────────┬─────────┘          └─────────┬────────┘
                │                       │                              │
                │              ┌────────▼─────────┐                    │
                │              │  Risk Engine      │◀───────────────────┘
                │              │  (limit checks    │  every signal/order
                │              │   pre-trade +      │
                │              │   continuous)      │
                │              └────────┬─────────┘
                │                       │ decisions + fills
                │              ┌────────▼─────────┐          ┌──────────────────┐
                └─────────────▶│  Results Store    │─────────▶│  Next.js App      │
                               │  (trades, equity, │  REST    │  Dashboard        │
                               │   metrics, runs)  │  / WS    │  + Wallet connect │
                               └──────────────────┘          └────────┬─────────┘
                                                                      │ sign / verify
                                                              ┌───────▼────────┐
                                                              │ Solana (devnet)│
                                                              │ Trade-journal │
                                                              │ program (PDA) │
                                                              └────────────────┘
```

### 2.2 Component responsibilities

**A. Data layer (`/ingest`)**
- Fetches Solana DEX pool metadata and OHLCV from CoinGecko and normalizes into a single schema.
- Local cache (DuckDB or SQLite parquet-style) so backtests are fast, cheap on API quota, and fully reproducible offline.
- Data validation on ingest: gap detection, timestamp alignment, volume sanity, outlier flagging. Every backtest records the exact dataset snapshot hash → reproducibility.

**B. Strategy DSL (`/strategy`)**
- Declarative JSON rule format compiled into executable signal functions.
- Three analysis layers mirror your original spec: trend (multi-timeframe), oscillation/momentum, and fundamental/context filters (liquidity, volume, pool age, holder concentration).
- Versioned: every backtest pins strategy version + config hash.

**C. Backtest engine (`/engine`)**
- Event-driven bar-by-bar loop (correct, no lookahead) with an optional vectorized fast path for screening.
- Realistic fill model: taker fees (configurable per pool/DEX), slippage model from pool liquidity/volume, spread assumption.
- Survivorship-bias control: pool universe is defined *as of a historical date* using pool creation/death data from CoinGecko — you can include "all pools that existed then," not "pools that exist now."
- Out-of-sample split (walk-forward) and seeded RNG → identical reruns.

**D. Risk engine (`/risk`)**
- Pre-trade gate + continuous monitoring. Fully configurable per run (see §5).
- Every blocked trade is logged with the exact limit breached — "risk visible" is a judging lens, so blocked trades are a feature, not an omission.

**E. Paper trading engine (`/paper`)**
- 24/7 loop over CoinGecko WebSocket prices; same strategy compiler and risk engine as backtests → forward testing with identical semantics.
- Devnet-only by design. No private keys for trading; only the wallet signature for identity/journal.

**F. API + dashboard (`/app`, `/web`)**
- FastAPI: backtest submission, results polling, live paper-trade stream.
- Next.js dashboard: strategy builder UI, run comparison, equity curve, risk panel, trade blotter, dead-pool explorer.

**G. Solana program (`/program`) — Anchor (Rust)**
- Minimal trade-journal program: one PDA per (user, run) storing signed trade hashes + run summary hash. Verifiable onchain provenance of the simulation. Deployed on devnet. Cheap, small, and demonstrates meaningful Solana use beyond wallet connect.

### 2.3 Request flows

*Backtest:* `POST /api/runs {strategy, universe, date_range, costs, risk, oos}` → data layer resolves dataset (cache or fetch) → engine runs in worker → results + metrics + dataset hash persisted → `GET /api/runs/{id}` streams progress.

*Paper trade:* wallet signs a login message (SIWS) → server starts a run keyed to wallet pubkey → WS pushes signals/fills/blocks → on run events, a devnet transaction writes the trade hash to the journal PDA.

---

## 3. Data layer detail — CoinGecko endpoints

Network ID for Solana: `solana`. Use the CoinGecko MCP server + TS/Python SDKs during development.

| Need | Endpoint family | Notes |
|---|---|---|
| Discover pools (incl. historical/ dead) | Onchain `megafilter` | Sort by pool creation time; filter network=solana. This is your survivorship-bias weapon — Analyst plan only |
| Pool OHLCV (minute/second, back to 2021) | Onchain pools OHLCV | Core backtest input; cache aggressively |
| Recent trades for execution quality | Onchain pool trades | Optional stretch: calibrate slippage model |
| Token metadata (mcap, age, categories) | Coins / onchain tokens | Fundamental filters: pool age, mcap, volume |
| Holder / security data | Token security & holders | Stretch filter: holder concentration risk flag |
| Live prices for paper trading | WebSocket (or simple price REST poll) | Paper engine heartbeat |
| Trending pools / new pools | Trending | Dashboard "fresh long tail" panel + demo narrative |

**Caching strategy (500k calls is plenty if you're disciplined):**
- Backtests declare a date range upfront; ingest once, store locally, reuse across runs.
- Cache granularity: pool-day parquet/DuckDB partitions. A typical run over 50 pools × 90 days of minute data is a few MB.
- Every run stores `dataset_hash` = SHA256 of sorted (pool_id, rows, timestamps) so any reported number can be recomputed exactly.

**Data validation (required by your spec and by judges' "numbers must be right"):**
- Reject gaps > N minutes without flag; zero-volume bar handling; duplicate timestamp dedup; timezone normalization to UTC; range checks (price <= 0, volume < 0).
- `data_quality` report attached to every run result (missing %, gap list) — shown in dashboard.

---

## 4. Strategy DSL design

### 4.1 Design goals
1. A trader can express a setup without code (JSON form in UI).
2. Same compiled strategy runs identically in backtest and paper mode.
3. Every parameter is explicit → reproducible and versionable.

### 4.2 Schema (v1)

```jsonc
{
  "version": "1.0.0",
  "name": "Trend pullback long",
  "universe": {                          // what to trade
    "network": "solana",
    "include_dead_pools": true,          // survivorship-bias toggle
    "min_liquidity_usd": 50000,
    "min_pool_age_days": 7,
    "max_pools": 100
  },
  "timeframes": ["1m", "15m", "1h", "4h"],
  "entry": {                             // ALL groups must agree (AND)
    "groups": [
      { "all": [                         // conditions inside a group = AND
        { "ind": "ema_cross", "fast": 20, "slow": 50,
          "tf": "1h", "direction": "bullish" },
        { "ind": "rsi", "length": 14, "tf": "15m",
          "op": "<", "value": 35 }       // pullback on lower TF
      ]},
      { "any": [                         // groups joined at entry level by AND,
        { "ind": "volume_spike", "tf": "15m", "mult": 2.0 },
        { "ind": "fundamental", "field": "volume_24h_usd", "op": ">", "value": 100000 }
      ]}
    ]
  },
  "exit": {
    "take_profit_pct": 8.0,
    "stop_loss_pct": 4.0,
    "conditions": [                      // optional signal-based exits
      { "ind": "ema_cross", "fast": 20, "slow": 50, "tf": "1h", "direction": "bearish" }
    ],
    "max_hold_bars": { "tf": "4h", "n": 18 }
  },
  "sizing": {
    "model": "fixed_usd",                // fixed_usd | pct_equity | atr_fraction
    "fixed_usd": 500,
    "max_concurrent_positions": 5
  },
  "costs": {                             // shown next to every result (track requirement)
    "taker_fee_bps": 25,                 // per-pool override possible
    "slippage_model": "liquidity_curve", // constant_bps | liquidity_curve
    "slippage_bps": 10
  },
  "oos": { "method": "walk_forward", "train_pct": 70, "folds": 1 },
  "seed": 42
}
```

### 4.3 Indicator library (v1 — keep it tight)

| Category | Indicators | Multi-TF? |
|---|---|---|
| Trend | EMA cross, EMA slope, ADX, MACD, Supertrend | yes |
| Oscillation | RSI, Stochastic, CCI, Williams %R | yes |
| Volatility | ATR, Bollinger position | yes |
| Volume | Volume spike (z-score/MA mult), OBV slope | yes |
| Fundamental/context | pool age, liquidity, 24h volume, mcap (from CoinGecko token meta), holder concentration (stretch) | n/a |

Rules engine semantics:
- Indicators computed per declared timeframe from base 1m/15m candles via resample (no lookahead: a 1h bar is only usable after it *closes*).
- Entry = all groups true at bar close; exit = TP/SL intrabar (conservative: stop checked before target when both hit in one bar) OR condition OR max hold.
- Compiler output is a deterministic function `(bars_by_tf, i) -> Signal` — same code path in backtester and paper trader.

### 4.4 Versioning & hashing
`strategy_hash = sha256(canonical_json(strategy))`. Every run stores it; dashboard diffs two strategy versions side by side (this is your "strategy versions" requirement from the original spec).

---

## 5. Backtest engine & risk engine internals

### 5.1 Event loop correctness
- Bar-by-bar state machine: `flat → signal → risk gate → fill → position → exit`.
- Orders fill at next bar open (or same bar close with explicit assumption flag — never same-bar signal *and* same-bar fill unless flagged as optimistic).
- Position accounting in USD; PnL includes fees + slippage on both legs.
- Concurrent positions per universe with per-position and portfolio-level risk.

### 5.2 Survivorship-bias control
- Universe resolver: given `as_of` date + filters, resolve the set of pools that *existed at that time* using megafilter pool-creation data and OHLCV availability. `include_dead_pools: true` keeps pools whose data stops before the end date; the engine marks them `died_at` and forces position close at last available price with a "pool death" flag in the trade record.
- Demo gold: same strategy, two universes (survivors-only vs. all-pools) → visibly different results.

### 5.3 Metrics (exact formulas in code + docs)
Total return %, CAGR (annualized from test duration), max drawdown % (and duration), profit factor, win rate, avg win / avg loss, expected payoff per trade, Sharpe/Sortino (bar-frequency), exposure %, fee+slippage drag total, per-pool breakdown, equity curve (time series), plus the data-quality report. Export: JSON + CSV + PDF report (stretch).

### 5.4 Risk engine (configurable per run — mirrors your spec §3)

| Control | Semantics |
|---|---|
| max_simulated_loss_usd | Halt run if cumulative realized+unrealized loss breaches |
| max_drawdown_pct | Halt if peak-to-trough equity drawdown breaches (configurable: hard halt or flatten-only) |
| daily_loss_limit_usd | Reset at 00:00 UTC; breach → no new entries until next day |
| max_positions | Portfolio-level concurrent cap |
| max_exposure_usd / _pct | Sum of open position notional cap |
| emergency_shutdown | Global kill switch: flattens all, halts run, requires explicit resume; a big red button in the dashboard |

Every check returns `{allowed: bool, reason_code, limit, current}` and is logged — dashboard shows a "blocked trades" table. This is how "risk is visible."

### 5.5 Reproducibility
Seeded RNG everywhere (slippage jitter, tie-breaks), `dataset_hash` + `strategy_hash` + config stored with the run, and a `reproduce` CLI: `python -m engine.reproduce run_id` → recomputes and diffs. Judges can verify numbers.

---

## 6. Paper trading engine

- Loop: WebSocket (or 5s REST poll fallback) → update bar buffers per timeframe → run compiled strategy → risk gate → simulated fill at current price with configured costs.
- Identical semantics to backtester (same compiler, same risk module) → forward testing is meaningful.
- Runs 24/7 as a worker; dashboard shows live status, open positions, today's PnL vs. daily loss limit, and a "flatten all / emergency stop" button.
- On each fill: compute `trade_hash = sha256(run_id, seq, side, price, qty, ts)`, and (devnet) send a small Anchor instruction storing the hash in the journal PDA. Journal = tamper-evident log of the simulation, verifiable by anyone.

## 7. Solana integration (two layers)

**Layer 1 — wallet identity (required):** Sign-In-With-Solana. Users connect Phantom/Solflare; strategies and runs are scoped to their pubkey. This alone satisfies "user connects a Solana wallet."

**Layer 2 — onchain trade journal (differentiator):** Anchor program on devnet.
- PDAs: `journal = PDA("journal", user_pubkey, run_id)`; each `record_trade` ix appends trade hash + prev hash (chain) → tamper-evident.
- `finalize_run` ix stores metrics hash. Dashboard links to Solana Explorer for each run's journal account.
- Demo line: "every simulated trade is hash-chained on Solana — you can verify the simulation wasn't fabricated," which directly answers the "fabricated results" disqualifier.

Keep the program tiny (~150 lines) so it doesn't eat your timeline.

## 8. Repo structure

```
solana-strategy-lab/
├── README.md                  # follows skeleton in §10
├── .env.example               # COINGECKO_API_KEY=, DATABASE_URL=, SOLANA_RPC= (devnet), no real keys
├── docs/                      # architecture.md (this doc), dsl.md, api.md, attribution (CoinGecko badge rules)
├── ingest/                    # CoinGecko fetchers, cache (DuckDB), validation
│   ├── coingecko_client.py
│   ├── universes.py           # survivorship-aware pool resolution
│   └── validate.py
├── strategy/
│   ├── schema.py              # DSL validation (pydantic)
│   ├── indicators.py          # EMA/RSI/ATR/ADX/MACD/BB/STOCH/CCI/OBV/volume spike
│   ├── compiler.py            # JSON -> executable signal fn
│   └── hash.py
├── engine/
│   ├── backtest.py            # event-driven loop
│   ├── fills.py               # fee/slippage models
│   ├── metrics.py
│   ├── walkforward.py
│   └── reproduce.py
├── risk/
│   ├── limits.py              # all limit types, pre-trade + continuous
│   └── audit.py               # blocked-trade log
├── paper/
│   ├── loop.py                # 24/7 worker (WebSocket)
│   └── journal.py             # Solana journal client
├── api/                       # FastAPI
│   ├── routes_runs.py
│   ├── routes_paper.py
│   └── ws.py
├── web/                       # Next.js 14 (app router)
│   ├── app/
│   │   ├── builder/           # strategy builder form
│   │   ├── runs/[id]/         # results + equity + risk panel + blocked trades
│   │   ├── compare/           # survivors vs all-pools side-by-side
│   │   ├── paper/             # live status + emergency stop
│   │   └── pools/             # dead-pool explorer (demo narrative)
│   ├── components/charts/     # lightweight-charts wrappers
│   └── lib/solana.ts          # wallet adapter + SIWS + journal client
├── program/                   # Anchor: trade-journal
│   ├── programs/trade_journal/src/lib.rs
│   └── tests/
└── scripts/
    ├── seed_demo.py           # demo dataset + canned runs
    └── demo_video_capture.md  # shot list for the 3-min video
```

## 9. Timeline (from 2 Dec; compress if you start later)

| Days | Deliverable | Exit criteria |
|---|---|---|
| **Dec 2–3** | Claim API Analyst key (before Dec 12!); repo skeleton; CoinGecko client + DuckDB cache; fetch OHLCV for ~20 demo pools | One pool's minute OHLCV cached, validated, hashed |
| **Dec 3–4** | Indicator library + resampling; unit tests with known-answer cases | RSI/EMA/ATR match TA-Lib reference values on synthetic series |
| **Dec 4–6** | Strategy DSL schema + compiler; JSON-schema-validated | Example strategy compiles and emits signals on cached data |
| **Dec 6–9** | Backtest engine: fills, concurrent positions, walk-forward, metrics | Reproduces a hand-computed 3-trade scenario exactly |
| **Dec 8–9** | Universes resolver (megafilter) + dead-pool handling; survivorship demo dataset | Same strategy: survivors vs all-pools results differ; dead pools flagged |
| **Dec 9–10** | Risk engine (all limits + audit log) | Each limit demonstrably blocks a trade in a test |
| **Dec 10–12** | FastAPI + dashboard: run submit, progress, results, equity curve, risk panel, compare view | Judge-flow usable end-to-end locally |
| **Dec 12–13** | Wallet connect (SIWS); Anchor journal program deployed to devnet; hash-chain writes | Fill appears on Solana Explorer |
| **Dec 13–14** | Paper trading loop live on WS; emergency stop; dashboard live tab | Run a visible 24h+ paper session (start by Dec 13 at latest) |
| **Dec 14–15** | Exportable report; polish; attribution badges; screenshots/GIFs | All README assets captured |
| **Dec 15–16** | README finalized; 3-min demo video recorded; repo scrubbed for keys; **submit** | Submission checklist §11 all green |
| **Dec 17–21** | Buffer: bugfixes, build-in-public posts, answer judge questions | — |

Critical path risks: megafilter access (if delayed, fall back to pool discovery via `/onchain/networks/solana/pools` + OHLCV availability), Anchor setup time (keep program minimal; wallet-only integration is the fallback), and the paper session needing ≥24h of live runtime before recording.

## 10. README skeleton (required sections from the track page)

```markdown
# Solana Strategy Lab
Survivorship-bias-free backtesting and 24/7 paper trading for Solana pools.

## Demo
[3-min video link] | [live app link]

## Quick start ( judges run this )
1. git clone … && cp .env.example .env   # paste your own CoinGecko key
2. docker compose up   (or: pnpm i && uv sync && make dev)
3. Open http://localhost:3000 — the demo dataset auto-seeds on first run.
4. Try: “Compare trend-pullback strategy: survivors vs. all pools.”

## How CoinGecko API is used
- Pool discovery incl. dead pools: onchain megafilter (network=solana, sort by creation time)
- Backtest data: pool OHLCV (minute history), cached in DuckDB with dataset_hash per run
- Live paper trading: WebSocket price streams
- Context filters: token metadata (mcap, volume, age)
Attribution: [CoinGecko badge] on every chart and table per the attribution guide.

## How Solana is used
- Wallet sign-in (SIWS) scopes strategies/runs to a user
- Paper-trade fills are hash-chained into an Anchor “trade journal” PDA on devnet
  (explorer link per run) — tamper-evident simulation provenance

## Architecture
[short diagram + link to docs/architecture.md]

## Strategy DSL
[JSON example + link to docs/dsl.md]

## Screenshots / GIFs
[2–4 required]

## Reproducibility
python -m engine.reproduce <run_id> — reruns any published number bit-for-bit.

## Built during the hackathon
Everything here was built from 2 Dec 2026. (Adjust if part existed before —
then document exactly what was built from 1 Dec per eligibility rules.)

## Limits & honesty
- Paper trading only; no live execution, no broker access.
- Results are simulations; fees/slippage assumptions are shown next to every result.
- Known limitations: [single-DEX fill model, minute-bar granularity, …]
```

## 11. 3-minute demo video shot list

1. **0:00–0:25 — Problem.** "Everyone backtests on survivors." Show SOL/USDC beautiful equity curve, then the same strategy on all-pools universe: drawdown, dead-pool flags. Line: *"The long tail is where strategies go to die — and nobody shows you the bodies."*
2. **0:25–1:10 — Build a setup.** Type the EMA-cross + RSI pullback rules into the builder (multi-timeframe visible). Mention DSL is versioned/hashed.
3. **1:10–1:50 — Numbers must be right.** Run backtest: progress, then results with fee/slippage drag shown, walk-forward split, per-pool table including pools that died (death flag, forced exit at last price).
4. **1:50–2:25 — Risk visible.** Risk panel: drawdown curve vs. limit, daily loss limit countdown, then force a breach live → run halts, blocked-trade log entries, emergency stop button.
5. **2:25–2:50 — Live + onchain.** Paper session running 24/7 (show uptime), fill appears, click explorer link → devnet tx with hash-chained trade journal.
6. **2:50–3:00 — Close.** "Define it, backtest it against everything that ever traded, risk-cap it, run it — Solana Strategy Lab."

## 12. Submission checklist

- [ ] Live app URL (or repo link if no UI — you have a UI, use it)
- [ ] Public GitHub repo, scrubbed: `git grep -i "x-cg-demo-api-key\|api_key"` clean; `.env.example` only
- [ ] 3-min video (YouTube/Loom/X, link-viewable by anyone)
- [ ] README with all required sections (§10) + 2–4 screenshots/GIFs
- [ ] "How Coingecko API is used" + "How Solana is used" sections present and accurate
- [ ] CoinGecko attribution on every data view (badge/image per attribution guide)
- [ ] No fabricated results — every demo number reproducible via `reproduce` command
- [ ] Analyst key claimed (before 12 Dec), usage within terms
- [ ] Submitted before deadline; build-in-public posts tagged @coingecko_api and @superteam (at least 2–3 during the build)

## 13. What changed vs. your original MT5 spec (for your records)

| Original spec item | Hackathon decision |
|---|---|
| MT5 compatibility | Dropped for hackathon; Solana DEX data via CoinGecko replaces it. Re-add an MT5 adapter post-hackathon as the same engine on CEX data |
| FA (fundamental analysis) | Reframed as CoinGecko onchain fundamentals: liquidity, volume, mcap, pool age, holder data |
| 24/7 auto-trading bot | Kept as paper-trading loop (explicitly allowed) |
| Risk management suite | Kept in full — it's a judging lens |
| Client deliverables (costs, handover docs, user manual) | Out of scope for hackathon; keep engine modular so the post-hackathon commercial version reuses it |
| Live order execution / broker access | Excluded by design (also your original constraint) |

---

## 14. Indicator registry and extensibility

### 14.1 Scope: architecture for breadth, small verified set at launch

"Support every indicator in the world" is a library project, not a two-week product. TA-Lib alone exposes around 150 functions, pandas-ta adds more with overlaps, and published Pine scripts add hundreds more, each with its own parameter semantics and repaint behaviour. Every one of them would need a known-answer test, defined multi-timeframe behaviour, defined streaming behaviour in the paper trader, and a registry entry the DSL can validate against. That is months.

Judges reward depth, not breadth. "Supports 500 indicators, 12 tested" loses to "20 indicators, every one audited for lookahead and pinned by version". So the deliverable is:

1. A registry that can host any indicator without touching the compiler or the UI.
2. A hand-verified core set of about 19 indicators, each with known-answer tests.
3. A TA-Lib bridge behind an "advanced" toggle, shipping only if it is green by 14 Dec.
4. No user-supplied indicator code during the sprint. Arbitrary code execution inside a worker is a security and debugging sinkhole, and it removes the ability to claim any indicator was audited.

### 14.2 Design goals

- One source of truth. Every indicator is an `IndicatorSpec`. The DSL compiler, the builder forms, the generated reference doc, and the test loop all derive from it. Adding an indicator never requires editing the compiler or the frontend.
- Lookahead-audited by construction. An indicator cannot be registered without declaring its streaming semantics and passing the causality probe, so "no lookahead" is enforced rather than asserted.
- One code path in backtest and paper trading. Same spec, same implementation, same warm-up contract.
- Reproducible. Indicator name, version, parameters and timeframe are part of `strategy_hash`.

### 14.3 The spec, the registry and the implementations

`IndicatorSpec` is metadata only: it validates, it documents, it generates forms. The maths lives in a separate implementation map, so the spec stays serialisable and hashable and no private attribute tricks are needed.

```python
# strategy/registry/base.py
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Category(StrEnum):
    TREND = "trend"
    OSCILLATOR = "oscillator"
    VOLATILITY = "volatility"
    VOLUME = "volume"
    CONTEXT = "context"  # CoinGecko pool and token metadata, not price maths


class ParamType(StrEnum):
    INT = "int"
    FLOAT = "float"
    BOOL = "bool"
    ENUM = "enum"


class InputField(StrEnum):
    OPEN = "open"
    HIGH = "high"
    LOW = "low"
    CLOSE = "close"
    VOLUME = "volume"
    NONE = "none"  # context indicators read pool metadata instead of candles


class StreamingMode(StrEnum):
    INCREMENTAL = "incremental"  # O(1) state per bar, required for the 24/7 worker
    WINDOW = "window"  # bounded recomputation over a trailing window
    BATCH_ONLY = "batch_only"  # registered, refused in paper mode with a clear error


class ParamSpec(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    type: ParamType
    default: float | int | bool | str
    minimum: float | None = None
    maximum: float | None = None
    step: float | None = None
    options: tuple[str, ...] | None = None
    doc: str = ""


class IndicatorSpec(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str  # canonical DSL name, for example "rsi" or "tl_adx"
    display_name: str
    category: Category
    version: str = "1.0.0"
    inputs: tuple[InputField, ...] = (InputField.CLOSE,)
    params: tuple[ParamSpec, ...] = ()
    outputs: tuple[str, ...]  # a condition addresses one output by name
    streaming: StreamingMode
    min_warmup_bars: int = 0
    origin: Literal["core", "talib_bridge", "custom"] = "core"
    talib_name: str | None = None
    audit: dict[str, object] = Field(default_factory=dict)
```

The registry holds specs, and implementations are attached separately:

```python
REGISTRY: dict[str, IndicatorSpec] = {}


@dataclass(frozen=True, slots=True)
class Implementation:
    """One callable per spec.

    batch: (bars, params) -> {output_name: list[float | None]}
    update: optional incremental state machine for INCREMENTAL specs.
    """

    batch: Callable[[Bars, Mapping[str, object]], dict[str, list[float | None]]]
    update: Callable[[object, Bar], dict[str, float | None]] | None = None


IMPLEMENTATIONS: dict[tuple[str, str], Implementation] = {}


def register(spec: IndicatorSpec, implementation: Implementation) -> IndicatorSpec:
    if spec.name in REGISTRY:
        raise ValueError(f"duplicate indicator: {spec.name}")
    if spec.origin != "custom" and spec.audit.get("passed") is not True:
        raise ValueError(f"{spec.name}: causality audit not passed, refusing registration")
    if spec.streaming is StreamingMode.INCREMENTAL and implementation.update is None:
        raise ValueError(f"{spec.name}: INCREMENTAL spec needs an update() state machine")
    REGISTRY[spec.name] = spec
    IMPLEMENTATIONS[(spec.name, spec.version)] = implementation
    return spec
```

### 14.4 Streaming modes

| Mode | Paper trading | Cost per bar | Used by |
|---|---|---|---|
| `INCREMENTAL` | yes | O(1) state update | every core indicator |
| `WINDOW` | yes | recompute over a declared trailing window, capped at 2,000 bars | TA-Lib bridge |
| `BATCH_ONLY` | no, engine refuses the session at start | full series each run | nothing in v1, reserved for Hilbert transform family and centred kernels |

Warm-up contract: the compiler emits `None` for the first `min_warmup_bars` outputs. A condition whose operand is `None` evaluates to false. It never raises, never pads with zero, and never guesses. This matches the rule in section 6.4 of the groundwork doc.

`WINDOW` mode is honest rather than incremental. Recomputing a causal function over a trailing window produces the same values as recomputing over full history, and the probe in 14.5 proves causality. The window is a declared constant per spec, so the cost is bounded and measurable; the worker logs a degraded state if the measured CPU per tick exceeds its budget.

### 14.5 The lookahead gate

Registration requires an audit record, and the audit is proved by code, not by promise:

1. No future indexing. At bar `i` the implementation reads only `bars[i - k]` for `k >= 0`.
2. No centred window. Any MA or kernel type that centres on the current bar is refused. For the bridge, the denylist is explicit (14.7).
3. Bar-close discipline. An indicator emits only on closed bars in both engines. Intrabar values may be displayed as provisional, never used for fills.
4. Reference validation. Outputs match a reference implementation within 1e-6 relative tolerance on three synthetic series: trend, sine, random walk. Core indicators are compared against hand-computed values and, where available, TA-Lib.

The causality probe runs for every registered indicator in one parametrised test:

```python
def assert_causal(name: str, version: str, bars: Bars, mutate_at: int) -> None:
    """Changing a future bar must not change an earlier output."""
    implementation = IMPLEMENTATIONS[(name, version)]
    params = default_params(REGISTRY[name])

    base = implementation.batch(bars, params)
    mutated_bars = bars.with_close(mutate_at, bars.close[mutate_at] * 1.5)
    mutated = implementation.batch(mutated_bars, params)

    for output in base:
        for index in range(mutate_at):
            assert_both_none_or_close(base[output][index], mutated[output][index])
```

One test loop covers the whole registry, so 140 bridged functions are audited without 140 test files.

### 14.6 Core set (hand verified, all `INCREMENTAL`)

| Category | Indicators |
|---|---|
| Trend | `sma`, `ema`, `ema_cross`, `ema_slope`, `macd`, `adx`, `supertrend` |
| Oscillator | `rsi`, `stoch`, `cci`, `willr` |
| Volatility | `atr`, `bollinger_pos` |
| Volume | `obv_slope`, `volume_spike` |
| Context | `pool_age_days`, `liquidity_usd`, `volume_24h_usd`, `holder_concentration` (stretch) |

Context indicators declare `inputs=(InputField.NONE,)` and are refreshed from cached CoinGecko pool metadata at bar close, so a strategy can gate entries on liquidity or pool age without the engine pretending metadata is a price series.

The five already implemented in `backend/src/strategy_lab/strategy/indicators.py` (`sma`, `ema`, `rsi`, `atr`, `true_range`) carry hand-computed tests today; the registry wraps them rather than rewriting them.

### 14.7 The TA-Lib bridge

TA-Lib's abstract interface exposes, per function, its display name, group, input price fields, parameter names and ranges, and output names. The bridge reads that metadata and registers functions as namespaced `tl_*` indicators, so no maths is reimplemented and no correctness risk is introduced by hand porting.

Verified before use: the exact key names in the abstract `info` structure are confirmed against the installed TA-Lib version, not assumed. The sketch below is illustrative of the shape, and the first task in that branch is to print one function's `info` and align the reader to it.

```python
# strategy/registry/talib_bridge.py
DENYLIST: dict[str, str] = {
    "MAVP": "variable-period moving average needs a period series, not a scalar",
    "MAMA": "mesa adaptive average is batch oriented, revisit after the sprint",
    "SAR": "needs the intrabar path; a bar-close approximation would mislead",
    "HT_DCPERIOD": "Hilbert transform family is batch oriented",
    # anything not reviewed defaults to denied
}

DEFAULT_PARAMS: dict[str, tuple[str, ...]] = {}  # filled from the abstract metadata


def spec_for(function_name: str) -> IndicatorSpec | None:
    if function_name in DENYLIST:
        return None
    metadata = read_abstract_metadata(function_name)  # verified, not guessed
    ...
    return IndicatorSpec(
        name=f"tl_{function_name.lower()}",
        display_name=f"{metadata.display_name} (TA-Lib)",
        category=category_from_group(metadata.group),
        inputs=tuple(inputs_from(metadata.price_fields)),
        params=tuple(params_from(metadata.parameters)),
        outputs=tuple(metadata.output_names),
        streaming=StreamingMode.WINDOW,
        min_warmup_bars=window,
        origin="talib_bridge",
        talib_name=function_name,
        audit={"passed": True, "method": "causality probe plus TA-Lib reference"},
    )
```

The denylist table is the audit trail. Every entry carries a reason, every unreviewed function is denied by default, and the table is published in `docs/indicators.md` so a judge can see what was excluded and why.

Bridge runtime is a single batch function in `WINDOW` mode, computing over `min(4 * max_params, 2000)` trailing bars. The probe in 14.5 runs over the bridged set in CI, so causality is proved for the bridge too, not assumed.

### 14.8 How the DSL uses the registry

The compiler resolves every condition against the registry, so an unknown indicator or a parameter out of range fails at compile time rather than mid-run:

```python
def compile_condition(condition: Condition, declared: Sequence[Timeframe]) -> CompiledOperand:
    spec = registry.get(condition.ind)  # raises UnknownIndicator with the known names
    params = validate_params(spec, condition)  # minimum, maximum, step, enum options
    if condition.tf not in declared:
        raise StrategyError(f"{condition.ind} uses {condition.tf}, which is not a declared timeframe")
    if condition.output not in spec.outputs:
        raise StrategyError(f"{spec.name} has no output named {condition.output}")
    return CompiledOperand(spec=spec, params=params, timeframe=condition.tf, output=condition.output)
```

The rule DSL in section 6.5 of the groundwork doc already names indicators by string (`{ind: ema, tf: 1h, period: 20}`). The registry makes that string resolvable and validated. No DSL shape change is required for the bridge: `{ind: tl_adx, tf: 1h, timeperiod: 14}` works the same way.

### 14.9 Generated artefacts

- Builder forms. Each `ParamSpec` renders a labelled control with the declared bounds, so the UI cannot offer a value the engine would reject. `min_warmup_bars` drives a "needs N bars of history" hint when the chosen date range is too short.
- Reference doc. `python -m strategy_lab.registry docs` writes `docs/indicators.md`: name, version, category, params with bounds, streaming mode, warm-up, audit status, and the bridge denylist with reasons. This file is evidence, not marketing.
- Tests. The causality probe and the reference comparison are parametrised over `REGISTRY`, so coverage follows the registry automatically.

### 14.10 Versioning and hashing

`strategy_hash` includes, for every indicator used, its name, version, parameters and timeframe. A strategy built on `rsi@1.0.0` keeps reproducing after `rsi@1.1.0` ships; the dashboard flags the newer version and offers a re-run diff. `reproduce` refuses a run whose pinned indicator versions are missing from the build, rather than silently substituting.

### 14.11 Custom indicators: deferred

User-supplied indicator code is out of scope for the sprint. If it ships later, it runs in a separate process with no network access and CPU, memory and wall-clock limits, and it is watermarked "unaudited" until it passes the same probe and reference checks. Shipping it during the hackathon would mean shipping an unaudited path next to an audited one, and a single unaudited indicator used in a demo run undermines the "numbers are right" claim.

### 14.12 Effort and shipping gate

| Piece | Estimate |
|---|---|
| `base.py`, registry, causality probe | 0.5 day |
| Core indicators to 19 with known-answer tests | 1.5 days |
| TA-Lib bridge, denylist review, reference tests | 1 day |
| Builder form generation from `ParamSpec` | 0.5 day |
| Total | about 3.5 days, placed after the core engine |

The core set and the registry are part of the product. The bridge ships behind an advanced toggle only if it is green by 14 Dec; if it is not, the toggle does not ship and the README says the bridge is registered but disabled. Nothing about the demo depends on the bridge, and the extensibility claim is demonstrated by the registry, not by a function count.
