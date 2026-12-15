"""Turn cached candles into a stored run, in one place.

The CLI, the API and the tests must all produce the same manifest for the same
inputs, so the sequence lives here rather than in each entry point: hash the
bars, run the engine, record the manifest, save the run. The single-pool and
portfolio paths share everything after the engine call, so a result cannot
differ because it was produced by a different entry point.

Every run also carries its time segments and its cost sensitivity table. Both
are deterministic functions of the bars and the config, so `reproduce` checks
them as well instead of trusting the stored copy.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from itertools import pairwise
from typing import TYPE_CHECKING, Any

from strategy_lab.engine.allocate import AllocationConfig
from strategy_lab.engine.costs import CostModel, SlippageModel
from strategy_lab.engine.loop import (
    ENGINE_VERSION,
    BacktestConfig,
    BacktestResult,
    PoolSpec,
    run_backtest,
    run_portfolio,
)
from strategy_lab.engine.manifest import (
    EXECUTION_MODEL,
    TERMINAL_POLICY,
    Manifest,
    build_manifest,
    hash_document,
)
from strategy_lab.engine.replay_inputs import DataOrigin, admission_reason, capture_inputs
from strategy_lab.engine.report import result_payload
from strategy_lab.engine.runstore import RunStore
from strategy_lab.engine.sensitivity import (
    DEFAULT_MULTIPLIERS,
    SENSITIVITY_VERSION,
    CostSensitivityRow,
    cost_sensitivity,
    sensitivity_document,
)
from strategy_lab.engine.splits import SPLIT_REPORT_VERSION, SplitConfig, split_report
from strategy_lab.ingest.client import candle_checksum
from strategy_lab.ingest.models import Candle, Timeframe
from strategy_lab.risk.config import RiskConfig
from strategy_lab.risk.events import RiskEvent
from strategy_lab.strategy.schema import Strategy

if TYPE_CHECKING:
    from strategy_lab.engine.replay import ReplayRecorder

__all__ = ["RunOutcome", "candle_quality", "portfolio_run", "single_pool_run"]


@dataclass(frozen=True, slots=True)
class RunOutcome:
    run_id: str
    manifest: Manifest
    result: BacktestResult
    payload: dict[str, Any]
    quality: dict[str, dict[str, object]]
    sensitivity: tuple[CostSensitivityRow, ...] = ()
    risk_events: tuple[RiskEvent, ...] = ()


def candle_quality(candles: Sequence[Candle], timeframe: Timeframe) -> dict[str, object]:
    """Count what is missing or flagged. Nothing here repairs or fills a bar."""
    step = timeframe.seconds
    gaps = 0
    missing = 0
    for previous, current in pairwise(candles):
        delta = current.ts - previous.ts
        if delta > step:
            gaps += 1
            missing += delta // step - 1
    return {
        "rows": len(candles),
        "first_ts": candles[0].ts if candles else None,
        "last_ts": candles[-1].ts if candles else None,
        "gaps": gaps,
        "missing_bars": missing,
        "flagged_bars": sum(1 for bar in candles if bar.flags),
        "zero_volume_bars": sum(1 for bar in candles if bar.v == 0.0),
    }


def single_pool_run(
    *,
    strategy: Strategy,
    pool_id: str,
    candles: Sequence[Candle],
    store: RunStore,
    initial_equity_usd: float = 10_000.0,
    costs: CostModel | None = None,
    risk: RiskConfig | None = None,
    allocation: AllocationConfig | None = None,
    split: SplitConfig | None = None,
    multipliers: Sequence[float] = DEFAULT_MULTIPLIERS,
    owner: str | None = None,
    label: str | None = None,
    api_calls: int = 0,
    code_state: tuple[str | None, bool] | None = None,
    clock: Callable[[], int] | None = None,
    nonce: str | None = None,
    record_replay: bool = True,
    data_origin: DataOrigin = "unknown",
    datasets: dict[str, Any] | None = None,
) -> RunOutcome:
    """Run one pool over the bars given, record the outcome, return it."""
    if not candles:
        raise ValueError(f"No candles for {pool_id}, so there is nothing to run")
    timeframe = strategy.base_timeframe
    model = costs or CostModel()
    risk_config = risk or RiskConfig()
    allocation_config = allocation or AllocationConfig()
    split_config = split or SplitConfig()
    bars = list(candles)
    config = BacktestConfig(
        initial_equity_usd=initial_equity_usd,
        costs=model,
        risk=risk_config,
    )

    def replay(replayed_costs: CostModel) -> BacktestResult:
        return run_backtest(
            strategy,
            bars,
            pool_id=pool_id,
            config=replace(config, costs=replayed_costs),
        )

    def recorded_replay(recorder: ReplayRecorder) -> BacktestResult:
        return run_backtest(strategy, bars, pool_id=pool_id, config=config, recorder=recorder)

    return _record(
        strategy=strategy,
        replay=replay,
        recorded_replay=recorded_replay,
        record_replay=record_replay,
        data_origin=data_origin,
        store=store,
        pools=[PoolSpec(pool_id=pool_id, candles=tuple(bars))],
        bars_by_pool={pool_id: bars},
        timeframe=timeframe,
        initial_equity_usd=initial_equity_usd,
        costs=model,
        risk=risk_config,
        allocation_document={
            "mode": "single-pool",
            "pool_ids": [pool_id],
            **allocation_config.document(),
        },
        split=split_config,
        multipliers=multipliers,
        owner=owner,
        label=label,
        api_calls=api_calls,
        code_state=code_state,
        clock=clock,
        nonce=nonce,
        datasets=datasets,
    )


def portfolio_run(
    *,
    strategy: Strategy,
    pools: Sequence[PoolSpec],
    store: RunStore,
    initial_equity_usd: float = 10_000.0,
    costs: CostModel | None = None,
    risk: RiskConfig | None = None,
    allocation: AllocationConfig | None = None,
    split: SplitConfig | None = None,
    multipliers: Sequence[float] = DEFAULT_MULTIPLIERS,
    owner: str | None = None,
    label: str | None = None,
    api_calls: int = 0,
    code_state: tuple[str | None, bool] | None = None,
    clock: Callable[[], int] | None = None,
    nonce: str | None = None,
    record_replay: bool = True,
    data_origin: DataOrigin = "unknown",
    datasets: dict[str, Any] | None = None,
) -> RunOutcome:
    """Run several pools on one timeline and one cash account."""
    specs = tuple(pools)
    if not specs:
        raise ValueError("a portfolio run needs at least one pool")
    timeframe = strategy.base_timeframe
    model = costs or CostModel()
    risk_config = risk or RiskConfig()
    allocation_config = allocation or AllocationConfig()
    split_config = split or SplitConfig()
    config = BacktestConfig(
        initial_equity_usd=initial_equity_usd,
        costs=model,
        risk=risk_config,
    )

    def replay(replayed_costs: CostModel) -> BacktestResult:
        return run_portfolio(
            strategy,
            specs,
            config=replace(config, costs=replayed_costs),
            allocation=allocation_config,
        )

    def recorded_replay(recorder: ReplayRecorder) -> BacktestResult:
        return run_portfolio(
            strategy, specs, config=config, allocation=allocation_config, recorder=recorder
        )

    pool_ids = sorted(spec.pool_id for spec in specs)
    return _record(
        strategy=strategy,
        replay=replay,
        recorded_replay=recorded_replay,
        record_replay=record_replay,
        data_origin=data_origin,
        store=store,
        pools=list(specs),
        bars_by_pool={spec.pool_id: list(spec.candles) for spec in specs},
        timeframe=timeframe,
        initial_equity_usd=initial_equity_usd,
        costs=model,
        risk=risk_config,
        allocation_document={
            "mode": "portfolio",
            "pool_ids": pool_ids,
            "declaration": [spec.pool_id for spec in specs],
            "symbols": {spec.pool_id: spec.symbol for spec in specs},
            **allocation_config.document(),
        },
        split=split_config,
        multipliers=multipliers,
        owner=owner,
        label=label,
        api_calls=api_calls,
        code_state=code_state,
        clock=clock,
        nonce=nonce,
        datasets=datasets,
    )


def _record(
    *,
    strategy: Strategy,
    replay: Callable[[CostModel], BacktestResult],
    recorded_replay: Callable[[ReplayRecorder], BacktestResult],
    record_replay: bool,
    data_origin: DataOrigin,
    store: RunStore,
    pools: Sequence[PoolSpec],
    bars_by_pool: dict[str, list[Candle]],
    timeframe: Timeframe,
    initial_equity_usd: float,
    costs: CostModel,
    risk: RiskConfig,
    allocation_document: dict[str, Any],
    split: SplitConfig,
    multipliers: Sequence[float],
    owner: str | None,
    label: str | None = None,
    api_calls: int,
    code_state: tuple[str | None, bool] | None,
    clock: Callable[[], int] | None,
    nonce: str | None,
    datasets: dict[str, Any] | None = None,
) -> RunOutcome:
    now = clock or (lambda: int(time.time()))
    quality = {pool_id: candle_quality(bars, timeframe) for pool_id, bars in bars_by_pool.items()}
    starts = [bars[0].ts for bars in bars_by_pool.values() if bars]
    ends = [bars[-1].ts + timeframe.seconds for bars in bars_by_pool.values() if bars]
    window_start = min(starts) if starts else None
    window_end = max(ends) if ends else None

    started_at = now()
    recorder, replay_reason = _replay_recorder(record_replay, bars_by_pool)
    result = recorded_replay(recorder) if recorder is not None else replay(costs)
    if recorder is not None:
        replay_reason = recorder.unavailable_reason
    finished_at = now()

    rows = cost_sensitivity(replay, costs, multipliers)
    segments = split_report(result, split)
    pool_ids = sorted(spec.pool_id for spec in pools)
    manifest = build_manifest(
        engine_version=ENGINE_VERSION,
        strategy_hash=strategy.strategy_hash(),
        strategy_document=strategy.canonical(),
        risk=risk,
        allocation=allocation_document,
        universe_hash=hash_document(
            {
                "pool_ids": pool_ids,
                "symbols": allocation_document.get("symbols", {}),
            }
        ),
        candle_hashes={
            f"{pool_id}:{timeframe.value}": candle_checksum(bars)
            for pool_id, bars in bars_by_pool.items()
        },
        base_timeframe=timeframe.value,
        window_start=window_start,
        window_end=window_end,
        initial_equity_usd=initial_equity_usd,
        costs=costs,
        validation={
            "execution_model": EXECUTION_MODEL,
            "terminal_policy": TERMINAL_POLICY,
            "candles": quality,
            "splits": split.document(),
            "split_report_version": SPLIT_REPORT_VERSION,
            "cost_sensitivity": {
                "multipliers": [row.multiplier for row in rows],
                **(
                    {"version": SENSITIVITY_VERSION}
                    if costs.slippage_model is SlippageModel.CPMM_LIQUIDITY
                    else {}
                ),
            },
            **({"datasets": datasets} if datasets is not None else {}),
        },
        api_calls=api_calls,
        result_hash=result.result_hash(),
        started_at=started_at,
        finished_at=finished_at,
        code_state=code_state,
    )
    run_id = _run_id(manifest.manifest_hash(), nonce)
    payload = result_payload(result)
    payload["splits"] = segments
    payload["cost_sensitivity"] = sensitivity_document(rows)
    events = result.risk_events
    store.save(
        run_id,
        manifest,
        payload,
        owner=owner,
        label=label,
        risk_events=[event.document(run_id=run_id) for event in events],
        replay_trace=recorder.document() if recorder is not None and recorder.collecting else None,
        replay_source=(
            capture_inputs(manifest, bars_by_pool, data_origin=data_origin)
            if recorder is not None and recorder.collecting
            else None
        ),
        replay_unavailable_reason=replay_reason,
        dataset_candles=bars_by_pool if datasets is not None else None,
    )
    return RunOutcome(
        run_id=run_id,
        manifest=manifest,
        result=result,
        payload=payload,
        quality=quality,
        sensitivity=rows,
        risk_events=events,
    )


def _replay_recorder(
    enabled: bool, bars_by_pool: dict[str, list[Candle]]
) -> tuple[ReplayRecorder | None, str | None]:
    if not enabled:
        return None, "notRecorded"
    reason = admission_reason(bars_by_pool)
    if reason is not None:
        return None, reason
    from strategy_lab.engine.replay import ReplayRecorder

    return ReplayRecorder(), None


def _run_id(manifest_hash: str, nonce: str | None) -> str:
    """A unique id that still spells the manifest it belongs to.

    The nonce keeps two identical runs in the same second apart without making
    the id depend on anything the caller has to reason about.
    """
    suffix = nonce if nonce is not None else str(time.time_ns())
    return "run_" + hashlib.sha256(f"{manifest_hash}:{suffix}".encode()).hexdigest()[:16]
