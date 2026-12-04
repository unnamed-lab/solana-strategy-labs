"""Turn cached candles into a stored run, in one place.

The CLI, the API and the tests must all produce the same manifest for the same
inputs, so the sequence lives here rather than in each entry point: hash the
bars, run the engine, record the manifest, save the run. The single-pool path is
the whole of it until the portfolio allocator lands.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

from strategy_lab.engine.allocate import AllocationConfig
from strategy_lab.engine.costs import CostModel
from strategy_lab.engine.loop import ENGINE_VERSION, BacktestConfig, BacktestResult, run_backtest
from strategy_lab.engine.manifest import Manifest, build_manifest, hash_document
from strategy_lab.engine.report import result_payload
from strategy_lab.engine.runstore import RunStore
from strategy_lab.ingest.client import candle_checksum
from strategy_lab.ingest.models import Candle, Timeframe
from strategy_lab.risk.config import RiskConfig
from strategy_lab.strategy.schema import Strategy

__all__ = ["RunOutcome", "candle_quality", "single_pool_run"]


@dataclass(frozen=True, slots=True)
class RunOutcome:
    run_id: str
    manifest: Manifest
    result: BacktestResult
    payload: dict[str, Any]
    quality: dict[str, object]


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
    owner: str | None = None,
    api_calls: int = 0,
    code_state: tuple[str | None, bool] | None = None,
    clock: Callable[[], int] | None = None,
    nonce: str | None = None,
) -> RunOutcome:
    """Run one pool over the bars given, record the outcome, return it."""
    if not candles:
        raise ValueError(f"No candles for {pool_id}, so there is nothing to run")
    timeframe = strategy.base_timeframe
    model = costs or CostModel()
    risk_config = risk or RiskConfig()
    allocation_config = allocation or AllocationConfig()
    now = clock or (lambda: int(time.time()))
    bars = list(candles)
    quality = candle_quality(bars, timeframe)
    window_start = bars[0].ts
    window_end = bars[-1].ts + timeframe.seconds

    started_at = now()
    result = run_backtest(
        strategy,
        bars,
        pool_id=pool_id,
        config=BacktestConfig(
            initial_equity_usd=initial_equity_usd,
            costs=model,
            risk=risk_config,
        ),
    )
    finished_at = now()

    manifest = build_manifest(
        engine_version=ENGINE_VERSION,
        strategy_hash=strategy.strategy_hash(),
        strategy_document=strategy.canonical(),
        risk=risk_config,
        allocation={
            "mode": "single-pool",
            "pool_ids": [pool_id],
            **allocation_config.document(),
        },
        universe_hash=hash_document({"pool_ids": [pool_id]}),
        candle_hashes={f"{pool_id}:{timeframe.value}": candle_checksum(bars)},
        base_timeframe=timeframe.value,
        window_start=window_start,
        window_end=window_end,
        initial_equity_usd=initial_equity_usd,
        costs=model,
        validation={"candles": {pool_id: quality}},
        api_calls=api_calls,
        result_hash=result.result_hash(),
        started_at=started_at,
        finished_at=finished_at,
        code_state=code_state,
    )
    run_id = _run_id(manifest.manifest_hash(), nonce)
    payload = result_payload(result)
    store.save(run_id, manifest, payload, owner=owner)
    return RunOutcome(
        run_id=run_id,
        manifest=manifest,
        result=result,
        payload=payload,
        quality=quality,
    )


def _run_id(manifest_hash: str, nonce: str | None) -> str:
    """A unique id that still spells the manifest it belongs to.

    The nonce keeps two identical runs in the same second apart without making
    the id depend on anything the caller has to reason about.
    """
    suffix = nonce if nonce is not None else str(time.time_ns())
    return "run_" + hashlib.sha256(f"{manifest_hash}:{suffix}".encode()).hexdigest()[:16]
