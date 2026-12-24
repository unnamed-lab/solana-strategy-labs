# Strategy Labs

Source: project AGENTS.md, existing implementation and the owner's product
positioning clarification, 12 Dec 2026.

Strategy Labs helps rule-based traders across crypto assets and Solana
pools decide whether to revise a setup after checking costs, drawdown and
unfilled exits. The Strategy Lab workspace uses indexed CoinGecko history:
coin OHLC reference series and Solana pool OHLCV, each validated before use.
Inactive pool records can remain in the cache, but missing and delisted
pools may be absent. This is survivorship-aware research. Engine 0.9.0 uses prior volume for participation and reports unsold
inventory at its last close separately from cash. Synthetic margin is an engine
model. No live orders are placed. See [feature status](..\README.md#feature-status).

Historical Replay explains an already-computed run. Users inspect signals, fills,
stops, exits and account state at a historical close. Recorded engine evidence is
authoritative. Missing data or unsupported events remain explicitly unavailable.
Playback settings cannot change simulation outcomes.

The current public workflow is historical simulation and recorded replay. Paper
session code is experimental and has no supported public workflow. Wallet sign-in
and result anchoring are in development. Live market integration, live execution,
multi-account coordination and automated stop management are planned, not
available. Nothing in the roadmap is a delivery or profitability promise.

The marketing identity is Strategy Labs. The operational research application
retains the visible workspace name Strategy Lab.

Pip is the lime pod mascot built from the Strategy Lab mark (the same three
bars, standing upright). He introduces the workflow in the README banner
and infographics, and explains contributing and the operator path in
CONTRIBUTING.md and RUNBOOK.md. He waves; he never trades, and he never
covers a number.
