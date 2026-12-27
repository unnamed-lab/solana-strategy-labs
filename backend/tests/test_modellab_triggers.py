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
    prediction_error_ratio: float | None = None,
    interval_coverage: float | None = None,
    error_breach_windows: int = 0,
    coverage_breach_windows: int = 0,
    decay_breach_windows: int = 0,
) -> TriggerState:
    return TriggerState(
        now=now,
        last_training_at=last_training_at,
        current_bars=current_bars,
        bars_at_last_training=bars_at_last_training,
        forward_samples=forward_samples,
        forward_return=forward_return,
        drift_z=drift_z,
        prediction_error_ratio=prediction_error_ratio,
        interval_coverage=interval_coverage,
        error_breach_windows=error_breach_windows,
        coverage_breach_windows=coverage_breach_windows,
        decay_breach_windows=decay_breach_windows,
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
    few = _state(forward_samples=29, forward_return=-0.5, decay_breach_windows=2)
    one_window = _state(forward_samples=30, forward_return=-0.5, decay_breach_windows=1)
    sustained = _state(forward_samples=30, forward_return=-0.5, decay_breach_windows=2)

    # when / then
    assert "decay" not in evaluate_triggers(few, config).reasons
    assert "decay" not in evaluate_triggers(one_window, config).reasons
    assert "decay" in evaluate_triggers(sustained, config).reasons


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


def test_prediction_error_trigger_requires_two_windows_and_more_than_125_percent() -> None:
    # given enough matured outcomes but boundary and one-window diagnostics
    config = TriggerConfig(cooldown_seconds=0)
    boundary = _state(
        forward_samples=30,
        prediction_error_ratio=1.25,
        error_breach_windows=2,
    )
    one_window = _state(
        forward_samples=30,
        prediction_error_ratio=1.3,
        error_breach_windows=1,
    )
    sustained = _state(
        forward_samples=30,
        prediction_error_ratio=1.3,
        error_breach_windows=2,
    )

    # when / then only sustained evidence above 1.25x asks for a challenger
    assert "prediction_error" not in evaluate_triggers(boundary, config).reasons
    assert "prediction_error" not in evaluate_triggers(one_window, config).reasons
    assert "prediction_error" in evaluate_triggers(sustained, config).reasons


def test_interval_coverage_trigger_is_strict_below_80_percent_and_sustained() -> None:
    # given coverage at the boundary, an isolated breach and two breaches
    config = TriggerConfig(cooldown_seconds=0)
    boundary = _state(forward_samples=30, interval_coverage=0.8, coverage_breach_windows=2)
    one_window = _state(forward_samples=30, interval_coverage=0.79, coverage_breach_windows=1)
    sustained = _state(forward_samples=30, interval_coverage=0.79, coverage_breach_windows=2)

    # when / then coverage needs two complete sub-80% windows before retraining
    assert "interval_coverage" not in evaluate_triggers(boundary, config).reasons
    assert "interval_coverage" not in evaluate_triggers(one_window, config).reasons
    assert "interval_coverage" in evaluate_triggers(sustained, config).reasons


def test_monitoring_trigger_waits_for_the_minimum_mature_outcomes() -> None:
    # given extreme monitoring metrics but only 29 matured outcomes
    state = _state(
        forward_samples=29,
        prediction_error_ratio=2.0,
        interval_coverage=0.5,
        error_breach_windows=2,
        coverage_breach_windows=2,
    )

    # when / then no monitoring trigger can be manufactured from a small sample
    decision = evaluate_triggers(state, TriggerConfig(cooldown_seconds=0))
    assert "prediction_error" not in decision.reasons
    assert "interval_coverage" not in decision.reasons


def test_monitoring_trigger_is_suppressed_during_cooldown() -> None:
    # given two persistent failures immediately after a challenger run
    state = _state(
        last_training_at=NOW - 60,
        forward_samples=30,
        prediction_error_ratio=2.0,
        interval_coverage=0.5,
        error_breach_windows=2,
        coverage_breach_windows=2,
    )

    # when / then cooldown suppresses diagnostic triggers too
    decision = evaluate_triggers(state)
    assert decision.triggered is False
    assert decision.reasons == ()


def test_monitoring_inputs_reject_invalid_ratios_and_clock_regressions() -> None:
    # given invalid measured values and a data clock moving backwards
    with pytest.raises(ValueError, match="prediction_error_ratio"):
        _state(prediction_error_ratio=-0.1)
    with pytest.raises(ValueError, match="interval_coverage"):
        _state(interval_coverage=1.01)
    with pytest.raises(ValueError, match="last_training_at"):
        _state(now=NOW - 2 * 86_400, last_training_at=NOW)
    with pytest.raises(ValueError, match="bars_at_last_training"):
        _state(current_bars=99, bars_at_last_training=100)
    with pytest.raises(ValueError, match="decay_breach_windows"):
        _state(decay_breach_windows=-1)


def test_zero_variance_drift_can_flow_to_the_trigger_as_an_infinite_score() -> None:
    # given a constant reference whose recent mean has moved
    score = mean_shift_z([1.0, 1.0, 1.0], [2.0])

    # when / then an unbounded drift is represented and triggers, not rejected
    decision = evaluate_triggers(_state(drift_z=score))
    assert score == float("inf")
    assert "drift" in decision.reasons
