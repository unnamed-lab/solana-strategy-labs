# External platform patterns for Model Lab

30 December 2026 · User-supplied research context · Not an implementation decision

This note preserves the owner's comparison of five external projects for later architecture and research planning. The descriptions, licences and performance claims below are **as supplied by the owner**, not independently verified here. Consult upstream documentation and current licences before copying code, adding a dependency or relying on a benchmark. This note does not alter the [current state](PROJECT_STATE.md), [task ledger](TASK_LEDGER.md), [decisions](DECISIONS.md) or [research roadmap](ML_ADVANCED_RESEARCH_ROADMAP.md).

## Product fit and boundaries

The longer-term research objective is directional, magnitude, volatility and regime prediction across supported market classes, using a modular, provider-independent data → feature → model → evaluation pipeline. The present committed data scope is narrower. Crypto history uses the guarded CoinGecko ingest path; equity, FX and commodity research needs separate data rights, point-in-time (PIT) semantics, calendars and capability checks. The shared backtest engine remains the source of execution and cost truth. Prediction quality is Stage 1 evidence, not permission to trade or promote a model. Stage 2 requires net expectancy, cost and risk accounting, independent validation and explicit promotion. No live orders.

## Project-by-project reference

| Project | Pattern worth studying | Reuse versus avoid |
| --- | --- | --- |
| [Microsoft Qlib](https://github.com/microsoft/qlib) (reported MIT) | Loosely coupled data, model and workflow layers; PIT data handling; experiment → recorder → metrics tracking, reportedly backed by MLflow. | Adapt the interfaces and provenance model, not a stock-specific backtester or frictionless rebalance assumptions. The existing cache, manifests, embargo and exact fill/cost rules remain authoritative. |
| [Microsoft RD-Agent](https://github.com/microsoft/RD-Agent) (reported MIT) | Separate hypothesis/factor proposal from implementation and evaluation; alternate bounded feature and model experiments. | Explore offline proposals only, with counted trials, sandboxing, human review and the same leakage and cost gates as hand-built features. Do not introduce autonomous production LLM calls or treat its reported return improvements as transferable evidence. |
| [Goldman Sachs GS-Quant](https://github.com/goldmansachs/gs-quant) (reported Apache-2.0) | Cross-asset identifiers, instruments and selected portfolio-risk calculations. | Reference or evaluate isolated, self-contained maths only if a concrete need arises; check formulas against independent oracles. Do not depend on Marquee credentials/data or import the whole toolkit by default. |
| [JPMorgan Python Training](https://github.com/jpmorganchase/python-training) (reported Apache-2.0) | Reproducible, stepwise notebooks for analyst onboarding. | Borrow the teaching format for synthetic or licensed Strategy Lab examples; no production engine dependency or unapproved third-party data calls. |
| [Jane Street Agent Skills](https://github.com/janestreet/agent_skills) (reported MIT) | The `socratic-tutor` skill's staged skill map, diagnostics, one-question progression and review. | Inspiration for optional analyst education or result-interpretation help, not a market model or prediction feature. Do not embed an LLM tutor into the research engine. |

## Candidate work, in dependency order

These are **ideas for review**, not scheduled tasks or accepted architecture changes. Existing Model Lab contracts and ledger IDs take precedence.

1. **Map the existing pipeline before abstraction.** Inventory `ingest`, `modellab`, `engine`, research manifests and stores. Document where PIT availability, feature timestamps, labels, purge/embargo and cost profiles are enforced. Prefer additive adapters behind existing boundaries over an ETL rewrite. Parity check identical cached sequences and unchanged backtest hashes before a cutover.
2. **Provider-independent data interface.** Consider a small dataset/feed contract with explicit instrument identity, native timeframe, as-of availability, missing intervals, provenance, volume capability and market calendar. Retain the single guarded CoinGecko door and immutable cached evidence. A generic interface must not invent volume, fill gaps, infer historical universe membership from today's rank or make unsupported asset classes executable.
3. **Recorder-style experiment queries.** Extend the existing `ml_*` store, immutable manifests and trial ledger first. Record dataset and code hashes, split windows, label horizon, embargo, trial count, seed, costs, per-category metrics and promotion events. Compare this with Qlib/MLflow only after identifying a concrete query or audit gap; avoid double logging and a new dependency without a measured benefit. A trial-to-recorder mapping must preserve atomic publication and holdout reservations.
4. **Offline factor proposals.** If justified by a registered hypothesis, prototype bounded formulaic or LLM-assisted feature proposals outside the production database. Require causal timestamps, label-end purge, synthetic null and planted-edge controls, pre-registered selection, validation-only tuning and fresh independent holdouts. Record **all** trials; keep no-trade as a valid outcome. AUC or a single Sharpe gain is insufficient to establish net expectancy or statistical significance.
5. **Models, cross-asset risk and education.** Compare any Qlib-style allocation or ensemble with the existing engine's next-open fill and pessimistic cost rules; defer unsupported top-k or derivative assumptions. Explore GS-Quant risk functions only when the relevant instrument and pricing semantics are verified. Write notebooks and staged tutorials with synthetic or authorised data and clearly separated prediction, backtest and paper evidence.

## Proposed acceptance evidence before any adoption

- **Data parity:** equal canonical rows, capability flags and provenance hashes across old and proposed readers; no future observation visible at an earlier as-of time; explicit gap and missing-data refusal.
- **Experiment audit:** parameters, splits, costs, attempts, metrics and immutable evidence can be queried and reproduced without duplicate or partial publication.
- **Feature or model lift:** pre-registered comparison against baselines on untouched, embargoed periods, with per-asset/regime/class dispersion, uncertainty and realistic net costs. A null result remains recorded; no mandatory promotion quota.
- **Cross-asset support:** a research-only adapter proves identity, rights, calendars, corporate actions or sessions as applicable, and appropriate cost capabilities before claiming coverage. Two arbitrary ticker tests cannot prove universal support.
- **Operational impact:** measure runtime, memory and maintenance overhead against the existing pipeline before a new dependency or cutover.

The owner's suggested multi-week phases (audit, data abstraction, recorder, offline factor prototype, parity testing and non-disruptive cutover) are illustrative sequencing, not dates or authorisation to start work. In particular, the current archive rights/access gate and A4/A5 fresh-window controls still apply. Any copied implementation needs a separate licence and attribution review; the reported MIT/Apache licences are not a blanket approval for data reuse or hosted API access.
