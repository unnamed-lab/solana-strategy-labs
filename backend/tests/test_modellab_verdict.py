from __future__ import annotations

from typing import NotRequired, TypedDict

import pytest

from strategy_lab.modellab.verdict import (
    ForwardEvidence,
    detectable_effect,
    evaluate_verdict,
    filter_value,
    random_veto_percentile,
)


class PassingVerdictKwargs(TypedDict):
    paired_differences: list[float]
    all_returns: list[float]
    keep: list[bool]
    ci: tuple[float, float]
    random_veto_pct: float
    noise_passed: bool
    pessimistic_passed: bool
    risk_ok: bool
    detectable_effect_bps: NotRequired[float]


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
        paired_differences=[0.01] * 60,
        ci=(0.002, 0.02),
        random_veto_pct=0.99,
        noise_passed=True,
        pessimistic_passed=True,
        risk_ok=True,
        detectable_effect_bps=5.0,
        all_returns=[0.02] * 30 + [-0.01] * 30,
        keep=[True] * 30 + [False] * 30,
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


def test_vetoing_losses_without_positive_kept_expectancy_cannot_be_candidate() -> None:
    # given a filter that removes losses but every kept trade still loses
    record = evaluate_verdict(
        paired_differences=[0.01] * 60,
        all_returns=[-0.01] * 60,
        keep=[True] * 30 + [False] * 30,
        ci=(0.001, 0.02),
        random_veto_pct=0.99,
        noise_passed=True,
        pessimistic_passed=True,
        risk_ok=True,
        detectable_effect_bps=5.0,
    )

    # when / then improved filtering alone is not profitable expectancy
    assert record.verdict != "candidate"


def test_missing_confidence_interval_cannot_become_a_positive_verdict() -> None:
    # given positive paired differences but no uncertainty interval
    record = evaluate_verdict(
        paired_differences=[0.01] * 30,
        all_returns=[0.02] * 30,
        keep=[True] * 30,
        random_veto_pct=0.99,
        noise_passed=True,
        pessimistic_passed=True,
        risk_ok=True,
        detectable_effect_bps=5.0,
    )

    # when / then the extrema of the sample are not an interval estimate
    assert record.verdict == "inconclusive"
    assert "confidence interval missing" in record.reasons


def test_unmeasured_risk_is_not_treated_as_a_pass() -> None:
    # given every visible metric passes but the caller omitted the risk review
    record = evaluate_verdict(
        paired_differences=[0.01] * 60,
        all_returns=[0.02] * 30 + [-0.01] * 30,
        keep=[True] * 30 + [False] * 30,
        ci=(0.001, 0.02),
        random_veto_pct=0.99,
        noise_passed=True,
        pessimistic_passed=True,
    )

    # when / then missing risk evidence cannot approve a candidate
    assert record.verdict == "inconclusive"
    assert "risk evidence missing" in record.reasons


def test_missing_or_weak_detectability_keeps_verdict_inconclusive() -> None:
    # given positive economic evidence whose design either lacks MDE or exceeds 10 bps
    common: PassingVerdictKwargs = {
        "paired_differences": [0.01] * 60,
        "all_returns": [0.02] * 30 + [-0.01] * 30,
        "keep": [True] * 30 + [False] * 30,
        "ci": (0.001, 0.02),
        "random_veto_pct": 0.99,
        "noise_passed": True,
        "pessimistic_passed": True,
        "risk_ok": True,
    }

    # when / then missing or above-limit detectable effect cannot be approved
    missing = evaluate_verdict(**common)
    weak_kwargs: PassingVerdictKwargs = {**common, "detectable_effect_bps": 10.1}
    weak = evaluate_verdict(**weak_kwargs)
    assert missing.verdict == "inconclusive"
    assert "detectable effect evidence missing" in missing.reasons
    assert weak.verdict == "inconclusive"
    assert "detectable effect exceeds limit" in weak.reasons


def test_confirmation_requires_structured_fresh_forward_evidence() -> None:
    # given development evidence that passes and a sealed, mature forward window
    common: PassingVerdictKwargs = {
        "paired_differences": [0.01] * 60,
        "all_returns": [0.02] * 30 + [-0.01] * 30,
        "keep": [True] * 30 + [False] * 30,
        "ci": (0.001, 0.02),
        "random_veto_pct": 0.99,
        "noise_passed": True,
        "pessimistic_passed": True,
        "risk_ok": True,
        "detectable_effect_bps": 5.0,
    }
    candidate = evaluate_verdict(**common)
    evidence = ForwardEvidence(
        experiment_id="exp-forward",
        dataset_hash="a" * 64,
        result_hash="b" * 64,
        frozen_at=1_000,
        window_start=1_001,
        window_end=2_000,
        observed_at=2_001,
        event_count=100,
    )

    # when / then a data object alone cannot establish persistent confirmation
    unverified = evaluate_verdict(**common, forward_evidence=evidence)
    assert candidate.verdict == "candidate"
    assert unverified.verdict == "candidate"
    assert unverified.document()["forwardEvidence"] == evidence.document()
    assert "forward evidence requires persistent verification" in unverified.reasons


def test_forward_evidence_must_be_after_freeze_and_have_a_minimum_sample() -> None:
    # given a forward result with a window before freeze or too few mature events
    with pytest.raises(ValueError, match="after the model freeze"):
        ForwardEvidence(
            experiment_id="exp-forward",
            dataset_hash="a" * 64,
            result_hash="b" * 64,
            frozen_at=2_000,
            window_start=1_000,
            window_end=2_000,
            observed_at=2_001,
            event_count=100,
        )
    with pytest.raises(ValueError, match="minimum event count"):
        ForwardEvidence(
            experiment_id="exp-forward",
            dataset_hash="a" * 64,
            result_hash="b" * 64,
            frozen_at=1_000,
            window_start=1_001,
            window_end=2_000,
            observed_at=2_001,
            event_count=29,
        )


def test_invalid_interval_and_random_veto_evidence_are_refused() -> None:
    # given malformed uncertainty or random-veto evidence
    with pytest.raises(ValueError, match="confidence interval"):
        evaluate_verdict(paired_differences=[0.01] * 4, ci=(0.1, 0.0))
    with pytest.raises(ValueError, match="random-veto percentile"):
        evaluate_verdict(paired_differences=[0.01] * 4, random_veto_pct=1.1)
