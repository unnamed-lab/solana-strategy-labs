# Model Lab: updating the ML after go-live

**Date:** 2026-12-24. **Companion to** [MODEL_LAB_AUDIT.md](MODEL_LAB_AUDIT.md)
sections 5, 8 and 9. **Status:** design. The machinery lands in ML-02 (jobs),
ML-05 (registry) and ML-07 (triggers); this note fixes the protocol before
any of it can promote anything.

## Short answer

Yes. A deployed Model Lab keeps learning from new validated evidence, but
production never changes silently. Retraining produces a challenger in the
background; the challenger earns promotion by beating the champion under
rules fixed in advance; a person (or a narrowly bounded automatic rule the
owner pre-approved) records the promotion; rollback is one appended event;
and sessions already running keep the frozen snapshot they started with.
Live order execution is not part of this loop and stays a separate,
explicitly authorised phase.

## The loop

```text
closed bars land -> dataset snapshot v(n+1)   (ML-02a: content hash)
                 -> splits + features         (ML-01 contract, registry)
                 -> challenger training job   (worker, bounded, cancellable)
                 -> champion vs challenger    (validation + untouched holdout
                                               + forward paper evidence)
                 -> improvement explanation   (numbers from the record)
                 -> promotion event           (explicit, reason recorded)
                 -> new sessions use new champion
                    running sessions: frozen snapshot, untouched
                    rollback: new event pointing back
```

Every stage is idempotent and refuses loudly: a failed ingestion, a
snapshot whose hash no longer recomputes, a training job that times out,
or a challenger below threshold all leave the champion exactly as it was.
Completed folds and metrics are preserved on failure, never half-applied.

## When retraining triggers

Four triggers, each with its own guardrails. None of them trains on a
single trade or a single bar: that is noise dressed as learning.

| Trigger | Condition (defaults to tune in ML-07, stored as config) | Extra guard |
|---|---|---|
| Schedule | Weekly (or per experiment family) | Cooldown and concurrency caps |
| New evidence | Validated bars since the champion's dataset pass a minimum count and coverage share | Snapshot must recompute cleanly first |
| Decay | Forward paper metrics fall below a pre-set band for several consecutive windows | Minimum sample size before the band can fire |
| Drift | Feature distributions move beyond a set distance from the training snapshot | Quarantine: drift on corrupted data triggers investigation, not training |

A trigger starts a challenger job; it never promotes one. At most one
challenger per experiment family runs at a time, jobs have deadlines and
call budgets, and a dry-run estimate precedes any spend. If the budget
guard refuses, the loop stops and says so: the champion keeps serving.

## Holdout honesty over time

Each dataset version designates its own final holdout before training
starts. Once a challenger has been selected and reported against that
holdout, the span is spent as evidence: it may enter training data for
the next dataset version only as a recorded decision, with the
experiments-attempted counter carried forward so repeated peeking stays
visible. A promoted model's reported holdout numbers always name the
dataset version that produced them. There is no silent refreshing of
"the test set".

## Promotion and rollback

Promotion requires, in order:

1. Challenger beats champion on the validation segment under the
   experiment's multi-objective scoring, with hard risk constraints met
   (the risk engine is outside the search and cannot be widened by it).
2. Holdout report attached, including per-asset dispersion so one lucky
   market cannot carry the verdict, and calibration beside accuracy.
3. Improvement explanation covering what changed, the evidence, what
   improved or deteriorated, and remaining uncertainty.
4. An explicit promotion event with actor and reason. Automatic
   promotion, if ever enabled, must be a pre-approved rule with the same
   evidence attached; the default is manual.

Rollback appends a new event returning the pointer to the previous
champion. Nothing is edited or deleted, so the full history (including a
bad promotion and its evidence) remains auditable. Running paper sessions
are never migrated mid-flight: they finish on their frozen strategy and
model snapshot, exactly as the forward journal already guarantees.

## Go-live constraints that bind this design

- **Worker lifetime comes first.** The hosted backend recorded in
  December runs as a free-tier service that spins down; a training loop
  that assumes a 24/7 worker would fail silently. ML-07 therefore lands
  only behind the PAPER-003 hosting and feed gates, and jobs must
  survive restarts by state, not by memory.
- **Simulation only.** Until a separate execution phase is authorised,
  "live" means hosted simulation and forward paper. Model updates change
  recommendations and paper behaviour, never real orders.
- **Three budgets, separately guarded.** Market-data calls keep the
  existing soft/hard guard; training compute is bounded by job deadlines
  and concurrency; LLM spend stays optional (explanation drafting) and
  can be switched off without affecting the loop.
- **Paper evidence is weighted, not worshipped.** Forward paper outcomes
  calibrate and compare challengers (ML-08); they join training data
  only through a new dataset snapshot with full provenance, after replay
  parity is exact.

## What "the ML updated itself" will never mean here

- No risk limit disabled or widened by a learned component.
- No champion replaced without a persisted evaluation record.
- No training on bars whose snapshot hash fails to recompute.
- No volume feature on data whose provider volume is unavailable.
- No claim of profitability or certainty in any promotion explanation.

## Sequencing

ML-02 supplies snapshots and bounded jobs; ML-03 trains the first
challengers; ML-05 supplies the registry and promotion events; ML-07 adds
the triggers above. Until ML-07, updates are manual: an owner starts a
job from the Model Lab, reads the challenger report, and promotes or
rejects it. That manual loop is the same code path the triggers later
drive, so automating the trigger never changes what promotion means.
