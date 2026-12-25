from __future__ import annotations

import pytest

from strategy_lab.modellab.verdict import (
    detectable_effect,
    evaluate_verdict,
    filter_value,
    random_veto_percentile,
)


def test_detectable_effect_matches_power_table() -> None:
    # given independent events, keeping half, 80% power, one-sided 5%
    # when / then the smallest detectable lift in SD units
    assert detectable_effect(30) == pytest.approx(0.45, abs=0.01)
    assert detectable_effect(60) == pytest.approx(0.32, abs=0.01)
    assert detectable_effect(200) == pytest.approx(0.18, abs=0.01)
    assert detectable_effect(600) == pytest.approx(0.10, abs=0.01)


def test_filter_value_counts_vetoed_losses_as_gain() -> None:
    # given vetoed trades lost money
    returns = [0.02, -0.05, 0.01, -0.03]
    keep = [True, False, True, False]

    # when / then value is minus the vetoed sum per signal
    assert filter_value(returns, keep) == pytest.approx(0.02)


def test_random_veto_percentile_flags_a_real_filter() -> None:
    # given a filter that vetoes exactly the large losers
    returns = [0.01] * 50 + [-0.10] * 50
    keep = [True] * 50 + [False] * 50

    # when
    percentile = random_veto_percentile(returns, keep, seed=7, draws=500)

    # then random vetoes essentially never match it
    assert percentile >= 0.95


def test_verdict_defaults_to_inconclusive() -> None:
    # given a positive mean whose interval includes zero
    record = evaluate_verdict(
        paired_differences=[0.01, -0.02, 0.005, 0.0],
        ci=(-0.01, 0.03),
        random_veto_pct=0.5,
        noise_passed=False,
        pessimistic_passed=True,
        min_events=4,
    )

    # when / then
    assert record.verdict == "inconclusive"
    assert "interval includes zero" in record.reasons


def test_verdict_candidate_requires_all_gates() -> None:
    # given interval above zero, noise passed, veto percentile 0.99, pessimistic passed
    record = evaluate_verdict(
        paired_differences=[0.01] * 30,
        ci=(0.002, 0.02),
        random_veto_pct=0.99,
        noise_passed=True,
        pessimistic_passed=True,
    )

    # when / then
    assert record.verdict == "candidate"


def test_verdict_worse_on_pessimistic_failure() -> None:
    # given every other gate passed but pessimistic fills fail
    record = evaluate_verdict(
        paired_differences=[0.01] * 20,
        ci=(0.002, 0.02),
        random_veto_pct=0.99,
        noise_passed=True,
        pessimistic_passed=False,
    )

    # when / then
    assert record.verdict == "worse"
