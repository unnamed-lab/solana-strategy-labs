from __future__ import annotations

import pytest

from strategy_lab.modellab.rehearsal import (
    evaluate_locked_policy,
    fit_ridge_net,
    run_synthetic_rehearsal,
    select_net_policy,
)


def test_ridge_fit_and_validation_selection_ignore_holdout_perturbations() -> None:
    # given fixed training and validation data with two different holdout outcomes
    training_rows = [[float(index), float(index % 3)] for index in range(80)]
    training_returns = [0.004 * (row[0] - 40.0) - 0.001 * row[1] for row in training_rows]
    validation_rows = [[float(index) + 0.5, float(index % 3)] for index in range(20, 61)]
    validation_returns = [0.004 * (row[0] - 40.0) - 0.001 * row[1] for row in validation_rows]
    first_holdout = [0.004 * (row[0] - 40.0) - 0.001 * row[1] for row in validation_rows]
    changed_holdout = [-value + 0.5 for value in first_holdout]

    # when / then holdout bytes cannot change either the fitted model or validation choice
    first_model = fit_ridge_net(training_rows, training_returns)
    second_model = fit_ridge_net(training_rows, training_returns)
    first_selection = select_net_policy(
        [first_model.predict(row) for row in validation_rows], validation_returns, min_kept=10
    )
    second_selection = select_net_policy(
        [second_model.predict(row) for row in validation_rows], validation_returns, min_kept=10
    )
    assert first_model.document() == second_model.document()
    assert first_selection == second_selection
    assert first_holdout != changed_holdout
    first_judgement = evaluate_locked_policy(
        [first_model.predict(row) for row in validation_rows],
        first_holdout,
        first_selection,
        fresh=True,
        risk_ok=True,
        seed=11,
    )
    changed_judgement = evaluate_locked_policy(
        [first_model.predict(row) for row in validation_rows],
        changed_holdout,
        first_selection,
        fresh=True,
        risk_ok=True,
        seed=11,
    )
    assert first_judgement != changed_judgement


def test_selection_uses_fixed_bps_grid_and_has_an_explicit_no_trade_fallback() -> None:
    # given validation forecasts that never beat the unfiltered return
    forecasts = [-0.01] * 60
    returns = [0.002] * 60

    # when / then the policy stays flat rather than using a weak threshold
    selection = select_net_policy(forecasts, returns)
    assert selection.threshold is None
    assert selection.reason == "no positive validation improvement"


def test_cost_stress_can_reverse_a_policy_to_no_trade() -> None:
    # given an edge that is positive at base costs but negative at twice the costs
    forecasts = [0.01] * 100 + [-0.01] * 100
    gross = [0.01] * 100 + [-0.01] * 100
    base_net = [value - 0.006 for value in gross]
    stressed_net = [value - 0.012 for value in gross]

    # when / then the stressed execution case falls back to no trade
    assert select_net_policy(forecasts, base_net).threshold is not None
    stressed = select_net_policy(forecasts, stressed_net)
    assert stressed.threshold is None


def test_locked_policy_refuses_stale_inputs_risk_breaches_and_weak_power() -> None:
    # given a positive selected policy with outcomes that would otherwise pass
    forecasts = [0.01 if index % 2 == 0 else -0.01 for index in range(10_000)]
    returns = [0.02 if index % 2 == 0 else -0.01 for index in range(10_000)]
    selection = select_net_policy(forecasts, returns)
    assert selection.threshold is not None

    # when / then safety and power gates dominate a favourable economic result
    stale = evaluate_locked_policy(
        forecasts, returns, selection, fresh=False, risk_ok=True, seed=91
    )
    risk_refusal = evaluate_locked_policy(
        forecasts, returns, selection, fresh=True, risk_ok=False, seed=91
    )
    assert not stale.candidate and "stale inputs" in stale.reasons
    assert not risk_refusal.candidate and "risk cap broken" in risk_refusal.reasons


def test_synthetic_rehearsal_has_low_noise_false_positives_and_recovers_planted_edges() -> None:
    # given 200 independent noise worlds and 100 strong planted-edge worlds
    report = run_synthetic_rehearsal(seed=20261227, noise_trials=200, edge_trials=100)

    # when / then fixed controls meet the declared A3 limits
    assert report.noise_trials == 200
    assert report.edge_trials == 100
    assert report.noise_false_candidates <= 10
    assert report.edge_recoveries >= 80
    assert report.maximum_detectable_effect_bps <= 10.0


def test_synthetic_rehearsal_is_deterministic_for_its_seed() -> None:
    # given the complete declared rehearsal repeated with one fixed seed
    first = run_synthetic_rehearsal(seed=20261227, noise_trials=200, edge_trials=100)
    second = run_synthetic_rehearsal(seed=20261227, noise_trials=200, edge_trials=100)

    # when / then decisions and content hash reproduce exactly
    assert first == second
    assert len(first.result_hash) == 64


def test_ridge_fit_refuses_non_finite_and_misaligned_training_rows() -> None:
    # given malformed training evidence
    with pytest.raises(ValueError, match="aligned"):
        fit_ridge_net([[1.0], [2.0]], [0.1])
    with pytest.raises(ValueError, match="finite"):
        fit_ridge_net([[1.0], [float("nan")]], [0.1, 0.2])
