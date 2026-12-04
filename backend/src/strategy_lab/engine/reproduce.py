"""Re-run a stored result from the cache and prove it is the same result.

The gate is exact equality of `result_hash`, which covers every trade, every
equity point and every sizing decision. Anything else is a bug in the engine or
a different data set wearing the same run id, and both are worth failing loudly
over. A run whose candle hash no longer matches is refused before the engine
starts, because recomputing over changed bars would hide the change.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from strategy_lab.engine.loop import BacktestConfig, run_backtest
from strategy_lab.engine.manifest import (
    ManifestError,
    cost_model_from_document,
    hash_document,
    risk_config_document,
    risk_config_from_document,
)
from strategy_lab.engine.report import result_payload
from strategy_lab.engine.runstore import RunStore
from strategy_lab.ingest.client import candle_checksum
from strategy_lab.ingest.models import Candle, Timeframe
from strategy_lab.strategy.schema import Strategy

__all__ = ["CandleSource", "ReproduceReport", "first_divergence", "reproduce_run"]


class CandleSource(Protocol):
    """What a replay needs from the data layer, and nothing else."""

    def read_candles(
        self,
        pool_id: str,
        timeframe: Timeframe,
        *,
        start: int | None = None,
        end: int | None = None,
    ) -> list[Candle]: ...


@dataclass(frozen=True, slots=True)
class ReproduceReport:
    ok: bool
    run_id: str
    stored_hash: str
    recomputed_hash: str | None
    message: str
    first_divergence: str | None = None


def reproduce_run(
    run_id: str,
    *,
    store: RunStore,
    cache: CandleSource,
) -> ReproduceReport:
    stored = store.get(run_id)
    if stored is None:
        return ReproduceReport(
            ok=False,
            run_id=run_id,
            stored_hash="",
            recomputed_hash=None,
            message=f"No run with id {run_id}",
        )
    manifest = stored.manifest
    stored_hash = manifest.result_hash

    def refuse(message: str, *, divergence: str | None = None) -> ReproduceReport:
        return ReproduceReport(
            ok=False,
            run_id=run_id,
            stored_hash=stored_hash,
            recomputed_hash=None,
            message=message,
            first_divergence=divergence,
        )

    stored_payload_hash = stored.result.get("result_hash")
    if stored_payload_hash != stored_hash:
        return refuse(
            "The stored result does not match the hash in its manifest, so it was "
            "changed after the run. Nothing was recomputed.",
            divergence=f"payload hash {stored_payload_hash} -> manifest {stored_hash}",
        )

    try:
        strategy = Strategy.model_validate_json(manifest.strategy)
        risk = risk_config_from_document(manifest.risk_config)
        costs = cost_model_from_document(manifest.cost_model)
    except (ManifestError, ValueError) as exc:
        return refuse(f"The stored inputs cannot be read back: {exc}")

    if strategy.strategy_hash() != manifest.strategy_hash:
        return refuse("The stored strategy no longer hashes to the manifest")
    if hash_document(risk_config_document(risk)) != manifest.risk_hash:
        return refuse("The stored risk config no longer hashes to the manifest")

    timeframe = Timeframe.parse(manifest.base_timeframe)
    if len(manifest.candle_hashes) != 1:
        return refuse(
            "This run covers several pools. Replaying a portfolio needs the "
            "allocator, which is not built yet; the run is stored and unchanged."
        )
    key, expected_hash = next(iter(manifest.candle_hashes.items()))
    pool_id, separator, _ = key.rpartition(":")
    if not separator:
        return refuse(f"Malformed candle key in the manifest: {key}")

    candles = cache.read_candles(
        pool_id,
        timeframe,
        start=manifest.window_start,
        end=manifest.window_end,
    )
    actual_hash = candle_checksum(candles)
    if actual_hash != expected_hash:
        return refuse(
            "The cached candles are not the ones this run used, so it is a "
            "different run wearing the same id. Nothing was recomputed.",
            divergence=f"candle hash {expected_hash[:12]} -> {actual_hash[:12]}",
        )

    config = BacktestConfig(
        initial_equity_usd=manifest.initial_equity_usd,
        costs=costs,
        risk=risk,
    )
    fresh = run_backtest(strategy, candles, pool_id=pool_id, config=config)
    recomputed = fresh.result_hash()
    if recomputed != stored_hash:
        return ReproduceReport(
            ok=False,
            run_id=run_id,
            stored_hash=stored_hash,
            recomputed_hash=recomputed,
            message="The engine produced a different result from identical inputs",
            first_divergence=first_divergence(stored.result, result_payload(fresh)),
        )
    return ReproduceReport(
        ok=True,
        run_id=run_id,
        stored_hash=stored_hash,
        recomputed_hash=recomputed,
        message=f"Reproduced exactly from cache, hash {stored_hash[:12]}",
    )


def first_divergence(stored: dict[str, Any], fresh: dict[str, Any]) -> str:
    """Name the first trade or equity point that differs, with its bar."""
    for field in ("trades", "equity"):
        old_rows = stored.get(field) or []
        new_rows = fresh.get(field) or []
        if len(old_rows) != len(new_rows):
            return f"{field}: stored {len(old_rows)}, recomputed {len(new_rows)}"
        for index, (old, new) in enumerate(zip(old_rows, new_rows, strict=True)):
            if old == new:
                continue
            for key in sorted(set(old) | set(new)):
                if old.get(key) != new.get(key):
                    stamp = old.get("ts", old.get("entry_ts"))
                    return (
                        f"{field}[{index}] at bar {stamp}: "
                        f"{key} {old.get(key)!r} -> {new.get(key)!r}"
                    )
    for key in sorted(set(stored) | set(fresh)):
        if stored.get(key) != fresh.get(key):
            return f"{key} differs"
    return "the results differ in a field this report does not compare"
