"""Re-run a stored result from the cache and prove it is the same result.

The gate is exact equality of `result_hash`, which covers every trade, every
equity point and every sizing decision. Anything else is a bug in the engine or
a different data set wearing the same run id, and both are worth failing loudly
over. A run whose candle hash no longer matches is refused before the engine
starts, because recomputing over changed bars would hide the change.

The derived tables are checked too. The split segments and the cost sensitivity
rows are deterministic functions of the bars, the config and the result, so a
replay that reproduces the hash but not the table has still drifted.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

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
    ManifestError,
    cost_model_from_document,
    hash_document,
    risk_config_document,
    risk_config_from_document,
)
from strategy_lab.engine.report import result_payload
from strategy_lab.engine.runstore import RunStore
from strategy_lab.engine.sensitivity import (
    SENSITIVITY_VERSION,
    CostSensitivityRow,
    cost_sensitivity,
    sensitivity_document,
)
from strategy_lab.engine.splits import SPLIT_REPORT_VERSION, SplitConfig, split_report
from strategy_lab.ingest.client import candle_checksum
from strategy_lab.ingest.datasets import coin_id_of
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

    def read_coin_candles(
        self,
        coin_id: str,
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

    if manifest.engine_version != ENGINE_VERSION:
        return refuse(
            f"Stored engine {manifest.engine_version} is not supported by engine "
            f"{ENGINE_VERSION}. The original run was not changed; use its original "
            "engine build to reproduce it, or create a new run."
        )

    if (
        manifest.validation.get("execution_model") != EXECUTION_MODEL
        or manifest.validation.get("terminal_policy") != TERMINAL_POLICY
    ):
        return refuse("Unsupported execution or terminal policy. Nothing was recomputed.")
    report_version = manifest.validation.get("split_report_version", 1)
    if type(report_version) is not int or report_version not in (1, 2, SPLIT_REPORT_VERSION):
        return refuse("The stored split report version is unsupported. Nothing was recomputed.")

    try:
        version, multipliers = _sensitivity_settings(manifest.validation, stored.result)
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
    symbols: dict[str, str | None] = manifest.allocation.get("symbols") or {}
    specs: list[PoolSpec] = []
    for key, expected_hash in sorted(manifest.candle_hashes.items()):
        pool_id, separator, _ = key.rpartition(":")
        if not separator:
            return refuse(f"Malformed candle key in the manifest: {key}")
        if manifest.validation.get("datasets") is not None:
            frozen = store.dataset_candles(run_id, pool_id)
            if frozen is None:
                return refuse("The run's frozen dataset is missing. Nothing was recomputed.")
            candles = frozen
        else:
            coin_id = coin_id_of(pool_id)
            if coin_id is not None:
                candles = cache.read_coin_candles(
                    coin_id,
                    timeframe,
                    start=manifest.window_start,
                    end=manifest.window_end,
                )
            else:
                candles = cache.read_candles(
                    pool_id,
                    timeframe,
                    start=manifest.window_start,
                    end=manifest.window_end,
                )
        actual_hash = candle_checksum(candles)
        if actual_hash != expected_hash:
            return refuse(
                f"The cached candles for {pool_id} are not the ones this run used, "
                "so it is a different run wearing the same id. Nothing was recomputed.",
                divergence=f"{pool_id} candle hash {expected_hash[:12]} -> {actual_hash[:12]}",
            )
        specs.append(PoolSpec(pool_id=pool_id, candles=tuple(candles), symbol=symbols.get(pool_id)))

    declared = manifest.allocation.get("declaration") or [spec.pool_id for spec in specs]
    by_id = {spec.pool_id: spec for spec in specs}
    ordered = [by_id[pool_id] for pool_id in declared if pool_id in by_id]
    ordered.extend(spec for spec in specs if spec.pool_id not in declared)
    if not ordered:
        return refuse("The manifest lists no pools, so there is nothing to replay")

    config = BacktestConfig(
        initial_equity_usd=manifest.initial_equity_usd,
        costs=costs,
        risk=risk,
    )

    def replay(replayed_costs: CostModel) -> BacktestResult:
        settings = BacktestConfig(
            initial_equity_usd=config.initial_equity_usd,
            costs=replayed_costs,
            risk=config.risk,
        )
        if len(ordered) > 1 or manifest.allocation.get("mode") == "portfolio":
            return run_portfolio(
                strategy,
                ordered,
                config=settings,
                allocation=AllocationConfig.from_document(manifest.allocation),
            )
        only = ordered[0]
        return run_backtest(strategy, list(only.candles), pool_id=only.pool_id, config=settings)

    fresh = replay(costs)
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

    extras_divergence = _check_extras(
        stored.result,
        fresh,
        split=_split_config(manifest.validation),
        multipliers=multipliers,
        sensitivity_version=version,
        replay=replay,
        costs=costs,
        split_version=SPLIT_REPORT_VERSION if report_version >= 3 else 2,
    )
    if extras_divergence is not None:
        return ReproduceReport(
            ok=False,
            run_id=run_id,
            stored_hash=stored_hash,
            recomputed_hash=recomputed,
            message=(
                "The result is identical but its legacy split report differs from corrected "
                "timestamp attribution. The stored run was not changed; create a new run "
                "for a corrected report."
                if report_version == 1 and extras_divergence.startswith("splits")
                else "The result is identical but its derived tables are not"
            ),
            first_divergence=extras_divergence,
        )

    payload_divergence = _payload_divergence(stored.result, fresh)
    if payload_divergence is not None:
        return ReproduceReport(
            ok=False,
            run_id=run_id,
            stored_hash=stored_hash,
            recomputed_hash=recomputed,
            message=(
                "The engine still produces this hash, but the stored result document no "
                "longer matches what it produces, so it was edited after the run"
            ),
            first_divergence=payload_divergence,
        )

    events_divergence = _event_divergence(stored.risk_events, fresh, run_id=run_id)
    if events_divergence is not None:
        return ReproduceReport(
            ok=False,
            run_id=run_id,
            stored_hash=stored_hash,
            recomputed_hash=recomputed,
            message="The result is identical but its risk event log is not",
            first_divergence=events_divergence,
        )
    message = f"Reproduced exactly from cache, hash {stored_hash[:12]}"
    if version == 1 and multipliers and costs.slippage_model is SlippageModel.CPMM_LIQUIDITY:
        message += ". The legacy cost sensitivity table did not scale CPMM impact."
    return ReproduceReport(
        ok=True,
        run_id=run_id,
        stored_hash=stored_hash,
        recomputed_hash=recomputed,
        message=message,
    )


def _payload_divergence(stored: dict[str, Any], fresh: BacktestResult) -> str | None:
    """Compare the stored document with the fresh one, key by key.

    The hash covers the trades, the curve and the ledgers, but a stored document
    could still be edited in a field the hash does not cover: a metric, a
    timestamp, a quality note. Reproducing the numbers while the document says
    something else is not a reproduced run, so the document is compared too.

    The two derived tables are left out here because they are compared on their
    own, and a run written before they existed must still replay.
    """
    expected = result_payload(fresh)
    if "net_pnl_usd" not in stored:
        expected.pop("net_pnl_usd")
    actual = {
        key: value for key, value in stored.items() if key not in {"splits", "cost_sensitivity"}
    }
    return first_divergence(actual, expected)


def _event_divergence(
    stored: Sequence[Mapping[str, Any]],
    fresh: BacktestResult,
    *,
    run_id: str,
) -> str | None:
    """The log is a function of the bars and the config, both already hashed.

    It is not part of `result_hash`, so a replay that agrees on every trade and
    still writes a different halt would otherwise pass. Checking it here keeps the
    claim that a stored run is the run that happened.
    """
    expected = [event.document(run_id=run_id) for event in fresh.risk_events]
    if len(stored) != len(expected):
        return f"risk events stored {len(stored)} -> replayed {len(expected)}"
    for index, (was, now) in enumerate(zip(stored, expected, strict=True)):
        if dict(was) != now:
            differing = sorted(key for key in now if was.get(key) != now[key])
            listed = ", ".join(differing) if differing else "fields the store does not carry"
            return f"risk event {index} differs on {listed}"
    return None


def _split_config(validation: dict[str, Any]) -> SplitConfig | None:
    document = validation.get("splits")
    if isinstance(document, dict):
        return SplitConfig.from_document(document)
    return None


def _sensitivity_settings(
    validation: dict[str, Any], result: dict[str, Any]
) -> tuple[int, tuple[float, ...] | None]:
    # Reports predating sensitivity have neither key. An empty list explicitly opts out.
    if "cost_sensitivity" not in validation and "cost_sensitivity" not in result:
        return 1, None
    document = validation.get("cost_sensitivity")
    if not isinstance(document, dict) or "cost_sensitivity" not in result:
        raise ManifestError("Incomplete cost sensitivity evidence")
    version = document.get("version", 1)
    if type(version) is not int or version not in (1, SENSITIVITY_VERSION):
        raise ManifestError("Unsupported cost sensitivity version")
    values = document.get("multipliers")
    if not isinstance(values, list) or any(
        type(value) not in (int, float) or value <= 0 or not math.isfinite(value)
        for value in values
    ):
        raise ManifestError("Invalid cost sensitivity multipliers")
    return version, tuple(values)


def _check_extras(
    stored: dict[str, Any],
    fresh: BacktestResult,
    *,
    split: SplitConfig | None,
    multipliers: tuple[float, ...] | None,
    sensitivity_version: int,
    replay: Callable[[CostModel], BacktestResult],
    costs: CostModel,
    split_version: int = SPLIT_REPORT_VERSION,
) -> str | None:
    """Compare the derived tables only when the stored run claims to have them.

    A run written before these tables existed has neither key, and refusing to
    replay it would punish an old row for a feature it predates.
    """
    if "splits" in stored and split is not None:
        expected = stored["splits"]
        actual = split_report(fresh, split, version=split_version)
        if expected != actual:
            return _document_divergence("splits", expected, actual)
    if multipliers is not None:
        expected = stored["cost_sensitivity"]
        rows: tuple[CostSensitivityRow, ...] = cost_sensitivity(
            replay, costs, multipliers, version=sensitivity_version
        )
        actual = sensitivity_document(rows)
        if expected != actual:
            return _document_divergence("cost_sensitivity", expected, actual)
    return None


def _document_divergence(label: str, expected: Any, actual: Any) -> str:
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key in sorted(set(expected) | set(actual)):
            if expected.get(key) != actual.get(key):
                return f"{label}.{key}: {expected.get(key)!r} -> {actual.get(key)!r}"
    return f"{label}: {expected!r} -> {actual!r}"


def first_divergence(stored: dict[str, Any], fresh: dict[str, Any]) -> str | None:
    """Name the first trade or equity point that differs, with its bar.

    None means the two documents agree, which the caller must be able to tell
    from a difference it could not name: a hash covers fields the payload does
    not carry, so "no named divergence" is a real answer.
    """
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
    return None
