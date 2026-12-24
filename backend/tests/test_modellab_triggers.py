from __future__ import annotations

import pytest

from strategy_lab.modellab.triggers import (
    TriggerConfig,
    TriggerState,
    evaluate_triggers,
    mean_shift_z,
)

NOW = 1_800_000_000


def _state(
    *,
    now: int = NOW,
    last_training_at: int | None = NOW - 30 * 86_400,
    current_bars: int = 10_000,
    bars_at_last_training: int = 10_000,
    forward_samples: int = 0,
    forward_return: float | None = None,
    drift_z: float | None = None,
) -> TriggerState:
    return TriggerState(
        now=now,
        last_training_at=last_training_at,
        current_bars=current_bars,
        bars_at_last_training=bars_at_last_training,
        forward_samples=forward_samples,
        forward_return=forward_return,
        drift_z=drift_z,
    )


def test_the_schedule_fires_after_the_interval() -> None:
    # given / when
    decision = evaluate_triggers(_state())

    # then
    assert decision.triggered is True
    assert decision.reasons == ("schedule",)


def test_the_schedule_has_not_fired_inside_the_interval() -> None:
    # given: trained yesterday, no new evidence, no decay, no drift
    state = _state(last_training_at=NOW - 86_400, bars_at_last_training=9_900, current_bars=9_950)

    # when
    decision = evaluate_triggers(state, TriggerConfig(cooldown_seconds=0))

    # then
    assert decision.triggered is False
    assert decision.reasons == ()


def test_cooldown_suppresses_every_trigger() -> None:
    # given: training just ran, yet drift is extreme
    state = _state(last_training_at=NOW - 60, drift_z=99.0)

    # when
    decision = evaluate_triggers(state)

    # then
    assert decision.triggered is False
    assert decision.suppressed[0].startswith("cooldown:")


def test_new_evidence_needs_the_minimum_bar_count() -> None:
    # given / when / then: 499 new bars are not enough, 500 are
    config = TriggerConfig(cooldown_seconds=0)
    short = _state(current_bars=10_499)
    enough = _state(current_bars=10_500)
    assert "new_evidence" not in evaluate_triggers(short, config).reasons
    assert "new_evidence" in evaluate_triggers(enough, config).reasons


def test_decay_needs_the_minimum_forward_samples() -> None:
    # given: a terrible return on too few samples is an anecdote
    config = TriggerConfig(cooldown_seconds=0)
    few = _state(forward_samples=29, forward_return=-0.5)
    many = _state(forward_samples=30, forward_return=-0.5)

    # when / then
    assert "decay" not in evaluate_triggers(few, config).reasons
    assert "decay" in evaluate_triggers(many, config).reasons


def test_drift_fires_at_the_threshold() -> None:
    # given / when / then
    config = TriggerConfig(cooldown_seconds=0)
    assert "drift" not in evaluate_triggers(_state(drift_z=2.9), config).reasons
    assert "drift" in evaluate_triggers(_state(drift_z=-3.0), config).reasons


def test_mean_shift_z_measures_recent_distance_in_reference_sigmas() -> None:
    # given / when / then
    assert mean_shift_z([0.0, 2.0], [1.0]) == 0.0
    assert mean_shift_z([0.0, 2.0], [3.0]) == pytest.approx(2.0)
    with pytest.raises(ValueError, match="at least two"):
        mean_shift_z([1.0], [2.0])


def test_invalid_trigger_config_is_refused() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="min_new_bars"):
        TriggerConfig(min_new_bars=0)
    with pytest.raises(ValueError, match="drift_z_min"):
        TriggerConfig(drift_z_min=0.0)
