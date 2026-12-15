from __future__ import annotations

import random
import sqlite3
from typing import Any

import pytest

from helpers import bar, make_manifest, simple_strategy, trending_bars
from strategy_lab.engine.allocate import (
    AllocationConfig,
    AllocationPolicy,
    EntryCandidate,
    allocate,
    rank_key,
    trailing_median_volume,
)
from strategy_lab.engine.runner import single_pool_run
from strategy_lab.engine.runstore import RunStore
from strategy_lab.risk.config import RiskConfig
from strategy_lab.risk.portfolio import PortfolioConstraint, PortfolioState


def candidate(
    pool: str,
    *,
    symbol: str | None = None,
    notional: float = 1_000.0,
    risk: float = 100.0,
    volume: float = 10_000.0,
    declared_rank: int = 0,
) -> EntryCandidate:
    return EntryCandidate(
        pool_id=pool,
        symbol=symbol or pool.upper(),
        planned_notional_usd=notional,
        planned_risk_usd=risk,
        trailing_median_volume_usd=volume,
        declared_rank=declared_rank,
    )


def state(**overrides: Any) -> PortfolioState:
    fields: dict[str, Any] = {"cash_usd": 100_000.0, "equity_usd": 100_000.0}
    fields.update(overrides)
    return PortfolioState(**fields)


def run(
    candidates: list[EntryCandidate],
    *,
    policy: AllocationPolicy = AllocationPolicy.LIQUIDITY_FIRST,
    risk: RiskConfig | None = None,
    start: PortfolioState | None = None,
) -> list[tuple[str, float, bool, PortfolioConstraint | None]]:
    allocation = allocate(
        candidates,
        config=AllocationConfig(policy=policy),
        state=start or state(),
        risk=risk or RiskConfig(),
    )
    return [
        (row.pool_id, row.approved_notional_usd, row.taken, row.constraint)
        for row in allocation.rows
    ]


def test_allocation_is_independent_of_signal_order() -> None:
    # given: six pools signal on one bar, and only five slots exist
    candidates = [candidate(f"pool-{index}", volume=1_000.0 * (index + 1)) for index in range(6)]

    # when
    first = run(candidates)
    shuffled = list(candidates)
    random.Random(7).shuffle(shuffled)  # noqa: S311 - a seeded shuffle, not a secret
    second = run(shuffled)

    # then: the walk is the same, including which pool lost the last slot
    assert first == second
    assert first[-1][0] == "pool-0"
    assert first[-1][2] is False


def test_a_binding_constraint_rejects_the_rest_with_its_name() -> None:
    # given: 10,000 of gross room, 9,800 already used, and three 100 USD signals
    candidates = [candidate(f"pool-{index}", notional=100.0, risk=10.0) for index in range(4)]
    start = state(cash_usd=10_000.0, equity_usd=10_000.0, gross_exposure_usd=9_800.0)

    # when
    rows = run(candidates, start=start)

    # then: the first two fit, and the rest are recorded against the ceiling
    assert [row[2] for row in rows] == [True, True, False, False]
    assert rows[2][3] is PortfolioConstraint.GROSS_EXPOSURE
    assert rows[3][3] is PortfolioConstraint.GROSS_EXPOSURE
    assert sum(row[1] for row in rows) == pytest.approx(200.0)


def test_liquidity_first_takes_the_deepest_pool() -> None:
    # given: one slot and two pools
    shallow = candidate("pool-a", volume=5_000.0)
    deep = candidate("pool-b", volume=50_000.0)

    # then
    assert rank_key(deep, AllocationPolicy.LIQUIDITY_FIRST) < rank_key(
        shallow, AllocationPolicy.LIQUIDITY_FIRST
    )
    assert run([shallow, deep], risk=RiskConfig(max_positions=1))[0][0] == "pool-b"


def test_risk_first_takes_the_smallest_planned_loss() -> None:
    # given
    wide = candidate("pool-a", risk=300.0)
    tight = candidate("pool-b", risk=50.0)

    # then
    assert rank_key(tight, AllocationPolicy.RISK_FIRST) < rank_key(
        wide, AllocationPolicy.RISK_FIRST
    )
    rows = run([wide, tight], policy=AllocationPolicy.RISK_FIRST, risk=RiskConfig(max_positions=1))
    assert rows[0][0] == "pool-b"


def test_equal_weight_follows_the_declared_order() -> None:
    # given: the second pool is the deepest, but the first was declared first
    first = candidate("pool-a", volume=1_000.0, declared_rank=0)
    second = candidate("pool-b", volume=90_000.0, declared_rank=1)

    # then
    assert rank_key(first, AllocationPolicy.EQUAL_WEIGHT) < rank_key(
        second, AllocationPolicy.EQUAL_WEIGHT
    )
    rows = run(
        [second, first],
        policy=AllocationPolicy.EQUAL_WEIGHT,
        risk=RiskConfig(max_positions=1),
    )
    assert rows[0][0] == "pool-a"


def test_the_pool_id_breaks_a_tie() -> None:
    # given: identical keys, so only the id can order them
    one = candidate("pool-a", volume=1_000.0, risk=10.0)
    two = candidate("pool-b", volume=1_000.0, risk=10.0)

    # then: every policy produces a total order
    for policy in AllocationPolicy:
        assert rank_key(one, policy) < rank_key(two, policy)


def test_a_per_token_refusal_does_not_stop_the_walk() -> None:
    # given: token A is at its ceiling, and pool-c holds a different token
    candidates = [
        candidate("pool-a", symbol="A", notional=2_000.0),
        candidate("pool-b", symbol="A", notional=1_000.0),
        candidate("pool-c", symbol="C", notional=1_000.0),
    ]
    start = state(
        cash_usd=10_000.0,
        equity_usd=10_000.0,
        symbol_notional={"A": 2_000.0},
    )

    # when
    rows = run(candidates, start=start)

    # then
    assert rows[0][2] is False
    assert rows[0][3] is PortfolioConstraint.SYMBOL_NOTIONAL
    assert rows[1][2] is False
    assert rows[2][2] is True


def test_the_allocation_policy_is_in_the_manifest_hash(connection: sqlite3.Connection) -> None:
    # given
    store = RunStore(connection)
    bars = trending_bars()
    strategy = simple_strategy()
    # Allocation identity is tested with fixed code provenance, not ambient git subprocess timing.
    code_state = (None, True)

    # when
    liquidity = single_pool_run(
        strategy=strategy,
        pool_id="pool-1",
        candles=bars,
        store=store,
        allocation=AllocationConfig(policy=AllocationPolicy.LIQUIDITY_FIRST),
        code_state=code_state,
    )
    risk_first = single_pool_run(
        strategy=strategy,
        pool_id="pool-1",
        candles=bars,
        store=store,
        allocation=AllocationConfig(policy=AllocationPolicy.RISK_FIRST),
        code_state=code_state,
    )
    repeat = single_pool_run(
        strategy=strategy,
        pool_id="pool-1",
        candles=bars,
        store=store,
        allocation=AllocationConfig(policy=AllocationPolicy.LIQUIDITY_FIRST),
        code_state=code_state,
        nonce="repeat",
    )

    # then: the policy is a provenance fact, and the same policy is the same run
    assert liquidity.manifest.allocation["policy"] == "liquidityFirst"
    assert liquidity.manifest.manifest_hash() != risk_first.manifest.manifest_hash()
    assert liquidity.manifest.manifest_hash() == repeat.manifest.manifest_hash()
    assert liquidity.manifest.allocation_hash != risk_first.manifest.allocation_hash


def test_the_policy_alone_changes_a_manifest_hash() -> None:
    # given: two manifests that differ only in the allocation document
    first = make_manifest(allocation=AllocationConfig().document())
    second = make_manifest(
        allocation=AllocationConfig(policy=AllocationPolicy.RISK_FIRST).document()
    )

    # then
    assert first.manifest_hash() != second.manifest_hash()


def test_trailing_median_volume_keeps_the_zero_volume_bars() -> None:
    # given: a pool that traded on one bar of the last three
    bars = [bar(0, 1, 1, 1, 1, v=100.0), bar(900, 1, 1, 1, 1, v=0.0), bar(1_800, 1, 1, 1, 1, v=0.0)]

    # then: the median is zero, because the pool is mostly dead
    assert trailing_median_volume(bars, 2, 3) == pytest.approx(0.0)


def test_trailing_median_volume_respects_the_lookback() -> None:
    # given
    bars = [
        bar(0, 1, 1, 1, 1, v=1_000.0),
        bar(900, 1, 1, 1, 1, v=10.0),
        bar(1_800, 1, 1, 1, 1, v=30.0),
    ]

    # then
    assert trailing_median_volume(bars, 2, 2) == pytest.approx(20.0)
    assert trailing_median_volume(bars, 0, 5) == pytest.approx(1_000.0)


def test_trailing_median_volume_refuses_a_bad_window() -> None:
    # given
    bars = [bar(0, 1, 1, 1, 1)]

    # then
    with pytest.raises(ValueError, match="outside the 1 bars"):
        trailing_median_volume(bars, 3, 2)
    with pytest.raises(ValueError, match="at least 1"):
        trailing_median_volume(bars, 0, 0)
