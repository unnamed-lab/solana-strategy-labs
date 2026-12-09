# Strategy Lab

Source: project AGENTS.md, existing implementation and the owner's replay brief,
8 Dec 2026. No additional product assumptions are introduced here.

Strategy Lab is a simulation-only research tool for traders testing rule-based
setups against Solana DEX pool history, including dead pools. It compares training,
validation and out-of-sample outcomes with explicit costs and risk assumptions.
Spot and synthetic margin use one deterministic engine. No live orders are placed.

Historical Replay explains an already-computed run. Users inspect market context,
signals, fills, stops, exits and account state at a historical close. Recorded
engine evidence is authoritative. Missing data or unsupported events remain
explicitly unavailable. Playback settings cannot change simulation outcomes.

Primary replay action: play, step or select a reached event to understand a decision.
Advanced evidence stays available without dominating the beginner's first view.
