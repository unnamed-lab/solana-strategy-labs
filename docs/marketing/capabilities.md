# Marketing claims, 13 December 2026

Source audit: two independent read-only agents plus lead inspection. This matrix
records source behaviour, not an operational deployment certification.

| Area | Status | Source evidence | Public wording |
|---|---|---|---|
| Builder and saving | Implemented | `web/components/strategies/strategy-builder.tsx:187`, `backend/src/strategy_lab/strategy/saved.py:257` | Build, save and reopen rules using a guest browser session |
| Historical backtests | Implemented, cache-dependent | `web/components/lab/research-lab.tsx:80`, `backend/src/strategy_lab/api/runs.py:163` | Test saved rules against validated cached pool candles |
| Signals/fills | Implemented with modelling caveat | `engine/loop.py` `_prior_volume`, `_try_close` | Completed-candle rules, next-open reference, prior turnover limit. Exits can fail. |
| Charts/indicators | Implemented | `web/components/lab/price-chart.tsx:115`, `web/lib/indicators/build.ts:239` | Inspect candle, volume and indicator views; visual studies are not run evidence |
| Recorded Replay | Implemented for admitted traces | `backend/src/strategy_lab/api/replay.py:20`, `web/components/replay/replay-screen.tsx:80` | Inspect supported saved runs, reached events and recorded account state |
| Segments | Implemented, continuous run | `backend/src/strategy_lab/engine/splits.py:34` | Default 60/20/20 chronological bar-count reporting; no independent fitting or repeated-peek guarantee |
| Costs | Implemented assumptions | `backend/src/strategy_lab/engine/costs.py:48`, `:124` | Modelled fees, network costs, slippage and partial entry fills |
| Sensitivity | Implemented | `backend/src/strategy_lab/engine/sensitivity.py:31` | Compare 1x and 2x execution costs, not doubled borrowing/liquidation parameters |
| Margin | Engine/API only, UI narrower | `backend/src/strategy_lab/api/build.py:106`, `web/components/strategies/strategy-builder.tsx:203` | Synthetic cross-margin engine, not an available perpetual venue or working website leverage ticket |
| Borrowing/liquidations | Engine implemented | `backend/src/strategy_lab/engine/loop.py:1674`, `:1714` | Modelled borrow interest and maintenance breaches, not exchange funding or intrabar certainty |
| Universe | Implemented, bounded cache | `backend/src/strategy_lab/api/research.py:374`, `web/app/universe/page.tsx` | Inspect cached Solana pools, including inactive records; not complete delisted coverage |
| Reports/comparison | Implemented | `web/components/reports/reports-screen.tsx`, `web/components/runs/runs-screen.tsx` | Stored outcomes, distributions and side-by-side runs; no persistent strategy version journal |
| Settings | Implemented local preferences | `web/components/settings/settings-screen.tsx` | Browser preferences and exports; not account billing/team management |
| Reproduction | Backend/CLI implemented | `backend/src/strategy_lab/engine/reproduce.py:112` | Recompute compatible runs using original inputs and compare differences |
| Paper sessions | Experimental backend, no page | `backend/src/strategy_lab/paper/fold.py:79`, `web/app` | Not marketed as an available workflow |
| Wallet/anchor | Backend only | `backend/src/strategy_lab/api/auth.py:56`, `api/anchor.py:64`, `web/components/runs/runs-screen.tsx:1163` | In development; no sign-in or blockchain-proof CTA |

## Exclusions and limitations

No live orders, perpetual funding, venue connectivity, reliable 24/7 paper
execution, guaranteed liquidity, complete survivor-free universe, guaranteed
future returns, automatic overfitting prevention, audited/certified security,
AI execution, customer proof or commercial plans.

Missing intervals remain gaps. Ending inventory is marked without a sale.
Only legacy runs may infer a pool-end sale. Borrow carry across gaps and adverse-OHLC
liquidation are modelling approximations. The 2x execution-cost table does not
scale the borrow rate or liquidation fee. Traces are access-controlled and
bounded; not all historical runs qualify. Checksums are not blockchain proof.

Static audit also raised paper-fold/staleness/ownership and anchor run-ownership
questions. These pre-existing paths are not touched or endorsed by this task;
they require their own correctness/security review before public promotion.

## Public roadmap wording, 12 December 2026

- **Available:** strategy construction, cached-history backtests, charting and
  indicators, admitted recorded replay, risk and cost reporting, saved runs and
  reports. Availability remains dependent on the deployment's cached data and
  the current website's spot research flow.
- **In development:** wallet sign-in and result-hash anchoring are backend-only;
  no corresponding public website flow is available.
- **Planned:** a public paper-trading workflow, live market integration, live
  order execution, multi-account monitoring and automated stop management.
  Paper-session backend code is experimental and is not a supported user flow.
- The plan mentions no live venues, protocols, account providers, delivery dates
  or operational guarantees. It is not a commitment that any planned feature will
  ship. No current code path places a live order or manages live-account risk.
