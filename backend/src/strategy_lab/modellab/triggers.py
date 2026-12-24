"""Retraining triggers for the live-update loop (ML-07).

Triggers start challenger training; they never promote anything (see
MODEL_LAB_LIVE_UPDATES.md). Every threshold lives in config, every figure
in the state is measured upstream, and a cooldown suppresses all triggers
so a bad week cannot spin the training budget. Decay needs a minimum
forward sample count: a handful of paper trades is an anecdote, not drift.

Pure functions over plain numbers: no clock reads inside (callers pass
`now`), which keeps the decisions reproducible from stored state.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

__all__ = [
    "TRIGGER_NAMES",
    "TriggerConfig",
    "TriggerDecision",
    "TriggerState",
    "evaluate_triggers",
    "mean_shift_z",
]

TRIGGER_NAMES = ("schedule", "new_evidence", "decay", "drift")


@dataclass(frozen=True, slots=True)
class TriggerConfig:
    schedule_interval_seconds: int = 7 * 86_400
    cooldown_seconds: int = 86_400
    min_new_bars: int = 500
    min_forward_samples: int = 30
    decay_below_return: float = -0.05
    drift_z_min: float = 3.0

    def __post_init__(self) -> None:
        if self.schedule_interval_seconds < 1:
            raise ValueError("schedule_interval_seconds must be at least 1")
        if self.cooldown_seconds < 0:
            raise ValueError("cooldown_seconds must not be negative")
        if self.min_new_bars < 1:
            raise ValueError("min_new_bars must be at least 1")
        if self.min_forward_samples < 1:
            raise ValueError("min_forward_samples must be at least 1")
        if not math.isfinite(self.decay_below_return):
            raise ValueError("decay_below_return must be finite")
        if not math.isfinite(self.drift_z_min) or self.drift_z_min <= 0:
            raise ValueError("drift_z_min must be finite and above 0")

    def document(self) -> dict[str, object]:
        return {
            "scheduleIntervalSeconds": self.schedule_interval_seconds,
            "cooldownSeconds": self.cooldown_seconds,
            "minNewBars": self.min_new_bars,
            "minForwardSamples": self.min_forward_samples,
            "decayBelowReturn": self.decay_below_return,
            "driftZMin": self.drift_z_min,
        }


@dataclass(frozen=True, slots=True)
class TriggerState:
    """Measured facts at decision time. `None` means not measured, not zero."""

    now: int
    last_training_at: int | None
    current_bars: int
    bars_at_last_training: int
    forward_samples: int
    forward_return: float | None
    drift_z: float | None

    def __post_init__(self) -> None:
        if self.current_bars < 0 or self.bars_at_last_training < 0:
            raise ValueError("bar counts must not be negative")
        if self.forward_samples < 0:
            raise ValueError("forward_samples must not be negative")
        if self.forward_return is not None and not math.isfinite(self.forward_return):
            raise ValueError("forward_return must be finite when measured")
        if self.drift_z is not None and not math.isfinite(self.drift_z):
            raise ValueError("drift_z must be finite when measured")


@dataclass(frozen=True, slots=True)
class TriggerDecision:
    triggered: bool
    reasons: tuple[str, ...]
    suppressed: tuple[str, ...]

    def document(self) -> dict[str, object]:
        return {
            "triggered": self.triggered,
            "reasons": list(self.reasons),
            "suppressed": list(self.suppressed),
        }


def mean_shift_z(reference: Sequence[float], recent: Sequence[float]) -> float:
    """Crude drift gauge: recent-minus-reference mean, in reference sigmas.

    Deliberately simple and labelled as such. A near-constant reference
    series has no usable sigma, so identical means score 0 and any real
    move refuses loudly instead of dividing by ~zero.
    """
    if len(reference) < 2 or not recent:
        raise ValueError("Drift needs at least two reference values and one recent value")
    if not all(math.isfinite(v) for v in reference) or not all(math.isfinite(v) for v in recent):
        raise ValueError("Drift inputs must be finite")
    reference_mean = sum(reference) / len(reference)
    variance = sum((v - reference_mean) ** 2 for v in reference) / len(reference)
    sigma = math.sqrt(variance)
    recent_mean = sum(recent) / len(recent)
    if sigma == 0:
        return 0.0 if recent_mean == reference_mean else math.inf
    return abs(recent_mean - reference_mean) / sigma


def evaluate_triggers(state: TriggerState, config: TriggerConfig | None = None) -> TriggerDecision:
    """Decide whether to start challenger training now. Never promotes."""
    cfg = config if config is not None else TriggerConfig()
    if (
        state.last_training_at is not None
        and state.now - state.last_training_at < cfg.cooldown_seconds
    ):
        remaining = cfg.cooldown_seconds - (state.now - state.last_training_at)
        return TriggerDecision(
            triggered=False,
            reasons=(),
            suppressed=(f"cooldown:{remaining}s",),
        )

    reasons: list[str] = []
    if (
        state.last_training_at is None
        or state.now - state.last_training_at >= cfg.schedule_interval_seconds
    ):
        reasons.append("schedule")
    new_bars = state.current_bars - state.bars_at_last_training
    if state.last_training_at is None:
        new_bars = state.current_bars
    if new_bars >= cfg.min_new_bars:
        reasons.append("new_evidence")
    if (
        state.forward_samples >= cfg.min_forward_samples
        and state.forward_return is not None
        and state.forward_return < cfg.decay_below_return
    ):
        reasons.append("decay")
    if state.drift_z is not None and abs(state.drift_z) >= cfg.drift_z_min:
        reasons.append("drift")
    return TriggerDecision(triggered=bool(reasons), reasons=tuple(reasons), suppressed=())
