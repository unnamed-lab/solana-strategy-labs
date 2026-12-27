from __future__ import annotations

import pytest

sklearn = pytest.importorskip("sklearn")

from strategy_lab.engine.costs import CostModel, SlippageModel  # noqa: E402
from strategy_lab.modellab.events import CostProfile, haircut_grid_returns, label_events  # noqa: E402
from strategy_lab.modellab.verdict import (  # noqa: E402
    block_bootstrap_ci,
    evaluate_verdict,
    random_veto_percentile,
    select_threshold_by_filter_value,
)
from test_modellab_events import _free_costs, _series, _strategy  # noqa: E402


def _paid_costs() -> CostModel:
    return CostModel(
        fee_bps=30.0,
        network_fee_usd=0.0,
        slippage_model=SlippageModel.REFERENCE_PRICE,
        base_slippage_bps=5.0,
    )


def test_haircut_grid_reprices_died_events_and_keeps_open_ones_censored() -> None:
    # given a dying pool labelled at a 50% haircut (series ends still open)
    candles = _series([100.0 + i for i in range(20)])
    events = label_events(
        _strategy(maxHoldBars=100),
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=_free_costs()),
        terminal_haircut=0.5,
    )
    died = [e for e in events if e.status == "died"]
    assert died

    # when the same events are repriced over the declared grid
    profile = CostProfile(costs=_free_costs())
    grid = haircut_grid_returns(events, base_haircut=0.5, profile=profile)

    # then long died returns fall monotonically to total loss at 100%
    idx = events.index(died[0])
    raw_values = [grid[h][idx] for h in (0.0, 0.25, 0.5, 0.75, 1.0)]
    values: list[float] = []
    for raw_value in raw_values:
        assert raw_value is not None
        values.append(raw_value)
    assert values[2] == pytest.approx(died[0].net_return)
    assert values[0] > values[1] > values[2] > values[3] > values[4]
    assert values[4] == pytest.approx(-1.0)

    # and open_at_end events stay censored (None) at every grid point
    open_events = label_events(
        _strategy(maxHoldBars=100),
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=_free_costs()),
    )
    open_grid = haircut_grid_returns(open_events, base_haircut=0.5, profile=profile)
    for e in open_events:
        if e.status == "open_at_end":
            pos = open_events.index(e)
            assert all(open_grid[h][pos] is None for h in open_grid)


def test_cost_scaled_labels_are_strictly_worse_at_double_cost() -> None:
    # given the same signals under 1x and 2x reference-price costs
    candles = _series([100.0 + i for i in range(20)])
    base = label_events(
        _strategy(), candles, instrument_id="synthetic", profile=CostProfile(costs=_paid_costs())
    )
    doubled = label_events(
        _strategy(),
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=_paid_costs().scaled(2.0)),
    )

    # then every closed event nets less at 2x and the profiles hash differently
    base_closed = {e.event_id: e for e in base if e.status == "closed"}
    assert base_closed
    for event in doubled:
        if event.event_id in base_closed and event.status == "closed":
            assert (
                event.net_return is not None and base_closed[event.event_id].net_return is not None
            )
            assert event.net_return < base_closed[event.event_id].net_return  # type: ignore[operator]
            assert event.cost_profile_hash != base_closed[event.event_id].cost_profile_hash


def test_verdict_needs_the_minimum_event_count() -> None:
    # given every other gate passing but too few events
    small = evaluate_verdict(
        paired_differences=[0.01] * 10,
        ci=(0.002, 0.02),
        random_veto_pct=0.99,
        noise_passed=True,
        pessimistic_passed=True,
    )
    # when / then insufficient evidence can never be a candidate
    assert small.verdict == "inconclusive"
    assert any("insufficient" in reason for reason in small.reasons)

    enough = evaluate_verdict(
        paired_differences=[0.01] * 30,
        ci=(0.002, 0.02),
        random_veto_pct=0.99,
        noise_passed=True,
        pessimistic_passed=True,
        risk_ok=True,
        detectable_effect_bps=5.0,
        all_returns=[0.02] * 15 + [-0.01] * 15,
        keep=[True] * 15 + [False] * 15,
    )
    assert enough.verdict == "candidate"


def test_threshold_selection_uses_only_the_supplied_validation_arrays() -> None:
    # given validation probs/returns where vetoing the low half wins money
    probs = [0.9] * 40 + [0.1] * 60
    returns = [0.02] * 40 + [-0.03] * 60

    # when / then the best eligible threshold is returned with its value
    threshold, value = select_threshold_by_filter_value(probs, returns, min_kept=30)
    assert threshold == 0.5
    assert value is not None and value > 0

    # and when no threshold keeps enough trades the result is explicitly None
    _threshold_none, value_none = select_threshold_by_filter_value(
        [0.9] * 5 + [0.1] * 95, returns, min_kept=30
    )
    assert value_none is None


def test_pooled_legacy_trainer_refuses_without_explicit_acknowledgement() -> None:
    # given / when / then: the stopped forward-label path cannot run by default
    from typing import Any, cast

    from strategy_lab.modellab.pooled import run_max_training

    with pytest.raises(RuntimeError, match="Legacy forward-label"):
        run_max_training(cast(Any, None), cast(Any, None), out_dir=cast(Any, None))


def test_noise_only_trials_rarely_earn_a_candidate_verdict() -> None:
    # given twenty seeded noise worlds through the full verdict gate stack
    import random

    positives = 0
    for seed in range(20):
        rng = random.Random(5000 + seed)  # noqa: S311 - seeded synthetic fixture
        diffs = [rng.gauss(0.0, 0.01) for _ in range(120)]
        keep = [rng.random() >= 0.5 for _ in range(120)]
        ci = block_bootstrap_ci(diffs, seed=seed, draws=300)
        pct = random_veto_percentile(diffs, keep, seed=seed, draws=200)
        record = evaluate_verdict(
            paired_differences=diffs,
            all_returns=diffs,
            keep=keep,
            ci=ci,
            random_veto_pct=pct,
            noise_passed=True,
            pessimistic_passed=True,
        )
        if record.verdict in ("candidate", "confirmed"):
            positives += 1

    # then false positives stay rare (deterministic seeds; observed count recorded)
    assert positives <= 2
