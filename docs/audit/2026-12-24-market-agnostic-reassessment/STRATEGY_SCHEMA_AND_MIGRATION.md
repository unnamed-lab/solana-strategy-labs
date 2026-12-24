# Strategy schema, Solana coupling inventory, migration plan

## Solana and pool coupling inventory

Reusable infrastructure first, because most of the system is already
instrument-agnostic in behaviour and only pool-shaped in names.

Reusable as-is (preserve): engine loop, metrics, splits, sensitivity,
reproduce/manifest, replay store; DSL compiler and indicator registry;
risk/sizing; cost models; cache provenance, fetch coverage, ledger, budget
guard, limiter, raw store; auth (wallet address is just an owner key; guest
and judge identities already generic); design system and shell components;
paper journal design and transactional store patterns.

Coupled, grouped by removal cost:

| Coupling | Where | Generalisation |
|---|---|---|
| Pool routes and network literal `solana` | `ingest/client.py:60` allowlist, `:319`, `:596`, `:909`; `pools.py:63` megafilter | Adapter parameterises network slug; Solana remains default instance |
| Dataset identity `network/token_side/pool_id` | `ingest/datasets.py:120`, asset path reuses `pool_id` for `coin:` (`:293`) | `dataset/v2` instrument identity (backtest doc) |
| Storage columns `pools`, `candles(pool_id)`, `paper_bars(pool_id)` | `store.py:46`, `paper_schema.py` tables | Additive `instrument_id` columns with backfill; legacy columns retained read-only |
| Run request `pool_ids`, web ticket `pool_ids: [poolId]` | `web/lib/lab/ticket.ts:185`, API schemas | Additive `instrument_ids` alias; `pool_ids` accepted during deprecation window |
| Universe concept = frozen Solana pool list | `ingest/universes.py`, `/universe` page | Becomes dataset collections: pool universes plus coin watchlists; survival framing preserved where data supports it |
| Lab pool-first forms and selectors | `web/components/lab/pool-history-form.tsx`, `research-market-selector.tsx` beside asset twins | One capability-aware picker (M3); forms merge behind adapter kinds |
| Wallet anchoring and web3 chunk | `anchor/`, Reports panel | Keep as optional proof feature; already deferred from page load (PERF-03) |
| Branding and prose | package name `solana-strategy-lab`, `docs/PRODUCT.md:6`, README | Market-agnostic copy; Solana named only where the adapter is Solana |

No working component needs blind deletion. The pool path becomes the
`PoolOhlcvAdapter` instance set; coins already prove the engine is shared.

## Schema v2 proposal (direction-first, additive over v1)

```yaml
schema: strategy/v2
name: EMA trend, both directions
version: 1.0.0
direction: both            # long_only | short_only | both (required in v2)
baseTimeframe: 1h          # signal timeframe; dataset interval declared separately at run
long:                      # present when direction includes long
  entry: { all: [...] }
  exit: { any: [...] }     # optional; stops may still exit
  stops: { stopLoss: ..., takeProfit: ..., trailing: ..., maxHoldBars: ... }
  sizing: { type: riskPct, pct: 1 }
short:                     # present when direction includes short
  entry: { any: [...] }
  exit: { any: [...] }
  stops: { ... }           # optional overrides; inherit long stops when absent
  sizing: { ... }
reversal: flat_first       # flat_first | flip_on_opposite | ignore_opposite
requires:                  # declared dataset needs, checked pre-run (capability)
  volume: false
  intervals: [1h, 4h]
```

Semantics pinned by tests, not by prose:

- `flat_first` (default, matches today's behaviour): opposite entry while
  positioned is ignored; after an exit fill, entries evaluate at next close.
- `flip_on_opposite`: opposite signal at close while positioned arms an
  exit at next open plus a narrowed re-entry decision at the following
  close; never a same-bar flip (fills happen at opens only). Both fees
  charged and recorded as two trades linked by a flip group id.
- `ignore_opposite`: explicit form of today's behaviour for strategies
  whose exit rule is the only exit; kept for migration fidelity.
- Both-signals-same-close refusal stays in every mode.
- Missing per-direction `exit` means signal exits disabled for that side;
  stops and max-hold still apply. Missing per-direction stops inherit the
  other side's stops only when `direction: both` and inheritance is
  declared; short-only must declare its own stop or a shared top-level stop.
- `direction` is stored in the document and hashed. Risk `allow_short`
  becomes a consistency check (direction short/both requires margin model
  whose instrument capability permits shorts), not the source of truth.
- Execution assumptions (costs, account model, borrow terms) stay run-level
  and hashed separately, as today. The strategy declares **requirements**;
  the run declares **terms**; M1 capabilities arbitrate before simulation.

Hypothetical shorts on reference series: only if the owner approves a
labelled mode (fixed reference slippage, modelled borrow rate, manifest and
UI stamped `hypothetical`). Default proposal in this audit: **not** in M2;
coin instruments remain long-only until a borrowable-base venue model exists.

## Migration and compatibility plan (reversible, expand-contract)

1. **Compiler dual-read**: internal IR accepts v1 and v2. V1 canonicalises to
   IR with `direction = shortEntry ? both : long_only`, shared exit/stops/
   sizing copied to both sides, `reversal: flat_first`. V1 documents are
   never rewritten in storage.
2. **Manifest**: records `schema` version and strategy hash of the stored
   document plus IR hash. Legacy v1 runs reproduce bit-identical results
   (existing FIN-04/FIN-11 tests are the regression gate).
3. **API**: run requests accept `instrument_ids` new, `pool_ids` deprecated
   alias mapping to pool instruments. Asset `coin:` ids map to
   `crypto:coingecko:<id>` at the boundary only.
4. **Database**: additive columns (`instrument_id` on candles-adjacent joins
   via new `instruments` table; dataset documents versioned by `schema`
   field). No destructive alters. Rollback = feature-flag back to v1 IR path
   and `pool_ids` reads; new columns are nullable and ignorable by old code.
5. **Web contracts**: zod schemas gain v2 discriminated union alongside v1;
   ticket builder emits v2 only after backend dual-read ships; saved
   strategies keep their stored version until the user edits and saves.
6. **Paper**: frozen session snapshots carry schema version; processing
   refuses unknown versions by name rather than guessing semantics.

## What explicitly does not change

- Stored runs, trades, equity points and replay artifacts: immutable.
- Engine evidence in replay: recorded events stay authoritative.
- Cost model hashes and legacy pool-ended sale semantics for old runs.
- Universe survival methodology for pools; coin datasets get coverage
  counts, not invented alive/dead labels.
