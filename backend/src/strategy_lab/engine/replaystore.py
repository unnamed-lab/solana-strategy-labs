"""Immutable, bounded replay sidecars, separate from legacy result identities.

Every stored frame is a complete checkpoint. Chunk hashes cover canonical JSON
content; the descriptor hash covers source binding and the complete chunk index.
These checksums are not signatures and are not covered by a run's on-chain memo.
"""

from __future__ import annotations

import hashlib
import json
import math
import sqlite3
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any, TypeGuard

from strategy_lab.engine.manifest import Manifest
from strategy_lab.engine.metrics import compute_metrics
from strategy_lab.engine.replay import MAX_DECODED_BYTES, MAX_EVENTS, RECORDER_VERSION
from strategy_lab.engine.replay_inputs import (
    MAX_FRAMES,
    MAX_POOLS,
    ReplayInputError,
    ReplayInputs,
    capture_inputs,
)
from strategy_lab.engine.types import EquityPoint, ExitReason, OpenPosition, PositionSide, Trade

# Heterogeneous recorder JSON is intentionally opaque beyond structural integrity.
# All values pass strict finite-JSON validation before serialisation or hashing.
Document = dict[str, Any]
MAX_DESCRIPTOR_BYTES = 8 * 1024 * 1024
MAX_CHUNK_BYTES = 1024 * 1024
MAX_CHUNK_FRAMES = 256
MAX_CHUNK_EVENTS = 4096
UNAVAILABLE_REASONS = frozenset(
    {
        "notRecorded",
        "missingCandles",
        "candleMismatch",
        "engineUnsupported",
        "resultMismatch",
        "traceMismatch",
        "tooLarge",
        "emptyRun",
    }
)


class ReplayError(ValueError):
    """A fixed reason code, never a database path or recorder evidence."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class ReplayChunk:
    index: int
    start_frame: int
    end_frame: int
    text: str


@dataclass(frozen=True, slots=True)
class ReplayArtifact:
    descriptor: Document
    chunks: tuple[ReplayChunk, ...] = ()


def _strict_json(value: object, *, depth: int = 0) -> None:
    if depth > 64:
        raise ReplayError("traceMismatch")
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ReplayError("traceMismatch")
        return
    if isinstance(value, list):
        for item in value:
            _strict_json(item, depth=depth + 1)
        return
    if isinstance(value, dict) and all(isinstance(key, str) for key in value):
        for item in value.values():
            _strict_json(item, depth=depth + 1)
        return
    raise ReplayError("traceMismatch")


def canonical_json(value: object) -> str:
    _strict_json(value)
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    )


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _hash(value: object) -> str:
    return _digest(canonical_json(value))


def _stored_json(value: object) -> str:
    """Match the unchanged RunStore encoding, including its whitespace."""
    _strict_json(value)
    return json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False)


def source_binding(
    manifest: Manifest, result: Document, risk_events: Sequence[Mapping[str, Any]]
) -> dict[str, str]:
    risk_text = "[" + ",".join(_stored_json(dict(event)) for event in risk_events) + "]"
    return {
        "manifest_document_hash": _digest(manifest.stored_json()),
        "result_payload_hash": _digest(_stored_json(result)),
        "risk_log_hash": _digest(risk_text),
    }


def _descriptor(
    run_id: str,
    manifest: Manifest,
    *,
    binding: Mapping[str, str] | None,
    reason: str | None,
    inputs: ReplayInputs | None = None,
) -> Document:
    pool_ids = sorted(key.rpartition(":")[0] for key in manifest.candle_hashes)
    return {
        "schema": "replay/v1",
        "run_id": run_id,
        "artifact_hash": None,
        "manifest_hash": manifest.manifest_hash(),
        "result_hash": manifest.result_hash,
        "engine_version": manifest.engine_version,
        "code_commit": manifest.code_commit,
        "code_dirty": manifest.code_dirty,
        "recorder_version": None,
        "trace_origin": None,
        "data_origin": inputs.data_origin if inputs is not None else "unknown",
        "status": "ready" if reason is None else "unavailable",
        "reason": reason,
        "base_timeframe": manifest.base_timeframe,
        "initial_equity_usd": manifest.initial_equity_usd,
        "frame_count": 0,
        "event_count": 0,
        "pools": [{"pool_id": pool_id} for pool_id in pool_ids],
        "chunks": [],
        "strategy": json.loads(manifest.strategy),
        "risk_config": manifest.risk_config,
        "cost_model": manifest.cost_model,
        "final_metrics": None,
        "effective_input": None,
        "candle_hashes": manifest.candle_hashes,
        "source_binding": dict(binding) if binding is not None else None,
        "indicators": [],
        "trace_metadata": {},
    }


def _seal(descriptor: Document, chunks: Sequence[ReplayChunk] = ()) -> ReplayArtifact:
    identity = {key: value for key, value in descriptor.items() if key != "artifact_hash"}
    descriptor["artifact_hash"] = _hash(identity)
    if len(canonical_json(descriptor).encode()) > MAX_DESCRIPTOR_BYTES:
        raise ReplayError("tooLarge")
    return ReplayArtifact(descriptor, tuple(chunks))


def prepare_artifact(
    run_id: str,
    manifest: Manifest,
    result: Document,
    risk_events: Sequence[Mapping[str, Any]],
    *,
    trace: Document | None,
    inputs: ReplayInputs | None = None,
    unavailable_reason: str | None = None,
) -> ReplayArtifact:
    """Prepare bytes before publication. Size refusals retain the ordinary run.

    A malformed trace or changed source is a bug and raises, allowing RunStore to
    roll back the whole operation. Only explicit absence/size refusals publish an
    unavailable descriptor, never a shortened ready trace.
    """
    binding = source_binding(manifest, result, risk_events)
    if unavailable_reason is not None or trace is None:
        reason = unavailable_reason or "notRecorded"
        if reason not in UNAVAILABLE_REASONS:
            raise ReplayError("traceMismatch")
        return _seal(_descriptor(run_id, manifest, binding=binding, reason=reason, inputs=inputs))
    if inputs is None:
        raise ReplayError("missingCandles")
    from strategy_lab.engine.loop import ENGINE_VERSION

    if (
        manifest.engine_version != ENGINE_VERSION
        or trace.get("recorder_version", RECORDER_VERSION) != RECORDER_VERSION
    ):
        return _seal(
            _descriptor(
                run_id, manifest, binding=binding, reason="engineUnsupported", inputs=inputs
            )
        )
    try:
        inputs = capture_inputs(manifest, inputs.candles, data_origin=inputs.data_origin)
    except ReplayInputError as exc:
        if exc.reason in {"tooLarge", "emptyRun"}:
            return _seal(_descriptor(run_id, manifest, binding=binding, reason=exc.reason))
        raise ReplayError(exc.reason) from exc
    descriptor = _descriptor(run_id, manifest, binding=binding, reason=None, inputs=inputs)
    try:
        _validate_trace(trace, inputs, manifest, result)
        _validate_parity(run_id, trace, result, risk_events)
        chunks, index = _chunks(run_id, _hash(binding), trace)
        descriptor.update(
            recorder_version=trace.get("recorder_version", RECORDER_VERSION),
            trace_origin="recorded",
            frame_count=len(trace["frames"]),
            event_count=len(trace["events"]),
            chunks=index,
            indicators=trace["indicators"],
            trace_metadata={
                key: value
                for key, value in trace.items()
                if key not in {"schema", "frames", "events", "indicators", "recorder_version"}
            },
            final_metrics=result["metrics"],
            effective_input={
                "window_start": manifest.window_start,
                "window_end": manifest.window_end,
                "candle_count": sum(map(len, inputs.candles.values())),
                "pools": [
                    {
                        "pool_id": pool_id,
                        "timeframe": manifest.base_timeframe,
                        "candle_count": len(bars),
                        "first_ts": bars[0].ts if bars else None,
                        "last_ts": bars[-1].ts if bars else None,
                        "candle_hash": manifest.candle_hashes[
                            f"{pool_id}:{manifest.base_timeframe}"
                        ],
                    }
                    for pool_id, bars in sorted(inputs.candles.items())
                ],
            },
        )
        artifact = _seal(descriptor, chunks)
        size = sum(item["bytes"] for item in index) + len(canonical_json(descriptor))
        if size > MAX_DECODED_BYTES:
            raise ReplayError("tooLarge")
        return artifact
    except ReplayError as exc:
        if exc.reason not in {"tooLarge", "emptyRun"}:
            raise
        return _seal(
            _descriptor(run_id, manifest, binding=binding, reason=exc.reason, inputs=inputs)
        )


def _integer(value: object) -> TypeGuard[int]:
    return type(value) is int


def _number(value: object) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float))


def _optional_number(value: object) -> bool:
    return value is None or _number(value)


def _optional_text(value: object) -> bool:
    return value is None or isinstance(value, str)


def _is_hash(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(character in "0123456789abcdef" for character in value)
    )


def _validate_descriptor(descriptor: Document) -> None:
    ready = descriptor.get("status") == "ready"
    pools = descriptor.get("pools")
    chunks = descriptor.get("chunks")
    if (
        descriptor.get("status") not in ("ready", "unavailable")
        or not isinstance(pools, list)
        or not isinstance(chunks, list)
        or not _integer(descriptor.get("frame_count"))
        or not _integer(descriptor.get("event_count"))
        or not 0 <= descriptor["frame_count"] <= MAX_FRAMES
        or not 0 <= descriptor["event_count"] <= MAX_EVENTS
        or len(chunks) > MAX_FRAMES
    ):
        raise ReplayError("traceMismatch")
    if not ready:
        if (
            descriptor.get("reason") not in UNAVAILABLE_REASONS
            or descriptor["frame_count"] != 0
            or descriptor["event_count"] != 0
            or chunks
        ):
            raise ReplayError("traceMismatch")
        return
    if (
        descriptor.get("trace_origin") != "recorded"
        or descriptor.get("reason") is not None
        or not isinstance(descriptor.get("recorder_version"), str)
        or not isinstance(descriptor.get("final_metrics"), dict)
        or not isinstance(descriptor.get("effective_input"), dict)
        or not 1 <= len(pools) <= MAX_POOLS
        or descriptor["frame_count"] == 0
        or not chunks
    ):
        raise ReplayError("traceMismatch")
    for pool in pools:
        if not isinstance(pool, dict) or not isinstance(pool.get("pool_id"), str):
            raise ReplayError("traceMismatch")
    if len({pool["pool_id"] for pool in pools}) != len(pools):
        raise ReplayError("traceMismatch")
    frame = seq = size = 0
    for index, chunk in enumerate(chunks):
        if not isinstance(chunk, dict) or not all(
            _integer(chunk.get(key))
            for key in ("index", "start_frame", "end_frame", "start_seq", "end_seq", "bytes")
        ):
            raise ReplayError("traceMismatch")
        if (
            chunk["index"] != index
            or chunk["start_frame"] != frame
            or not frame < chunk["end_frame"] <= frame + MAX_CHUNK_FRAMES
            or chunk["start_seq"] != seq
            or not seq <= chunk["end_seq"] <= seq + MAX_CHUNK_EVENTS
            or not 0 < chunk["bytes"] <= MAX_CHUNK_BYTES
            or not _is_hash(chunk.get("hash"))
        ):
            raise ReplayError("traceMismatch")
        frame, seq = chunk["end_frame"], chunk["end_seq"]
        size += chunk["bytes"]
    if frame != descriptor["frame_count"] or seq != descriptor["event_count"]:
        raise ReplayError("traceMismatch")
    if size > MAX_DECODED_BYTES:
        raise ReplayError("tooLarge")


def _validate_trace(
    trace: Document, inputs: ReplayInputs, manifest: Manifest, result: Document
) -> None:
    if trace.get("schema") != "replay-trace/v1":
        raise ReplayError("traceMismatch")
    frames, events = trace.get("frames"), trace.get("events")
    if not isinstance(frames, list) or not isinstance(events, list):
        raise ReplayError("traceMismatch")
    if len(frames) > MAX_FRAMES or len(events) > MAX_EVENTS:
        raise ReplayError("tooLarge")
    if not frames:
        raise ReplayError("emptyRun")
    if not isinstance(trace.get("indicators"), list):
        raise ReplayError("traceMismatch")
    version = trace.get("recorder_version", RECORDER_VERSION)
    if not isinstance(version, str) or not 1 <= len(version) <= 64:
        raise ReplayError("traceMismatch")
    _strict_json(trace)
    if (
        result.get("result_hash") != manifest.result_hash
        or result.get("engine_version") != manifest.engine_version
        or result.get("base_timeframe") != manifest.base_timeframe
        or result.get("initial_equity_usd") != manifest.initial_equity_usd
    ):
        raise ReplayError("resultMismatch")
    equity = result.get("equity")
    if not isinstance(equity, list) or len(equity) != len(frames):
        raise ReplayError("resultMismatch")
    next_indices = dict.fromkeys(inputs.candles, 0)
    event_ids: set[str] = set()
    cursor = 0
    previous_ts: int | None = None
    timeframe_seconds = _timeframe_seconds(manifest)
    for index, frame in enumerate(frames):
        if not isinstance(frame, dict):
            raise ReplayError("traceMismatch")
        ts = frame.get("ts")
        end = frame.get("event_end")
        if (
            frame.get("frame_index") != index
            or not _integer(frame.get("frame_index"))
            or not _integer(ts)
            or (previous_ts is not None and ts <= previous_ts)
            or not _integer(frame.get("close_ts"))
            or frame.get("close_ts") != ts + timeframe_seconds
            or not _integer(frame.get("event_start"))
            or frame["event_start"] != cursor
            or not _integer(end)
            or not cursor <= end <= len(events)
        ):
            raise ReplayError("traceMismatch")
        _validate_frame(frame, equity[index], inputs, next_indices)
        for seq in range(cursor, end):
            event = events[seq]
            if (
                not isinstance(event, dict)
                or not _integer(event.get("seq"))
                or event["seq"] != seq
                or not _integer(event.get("frame_index"))
                or event["frame_index"] != index
                or not _integer(event.get("ts"))
                or not isinstance(event.get("id"), str)
                or not event["id"]
                or event["id"] in event_ids
                or not isinstance(event.get("phase"), str)
                or not isinstance(event.get("kind"), str)
                or event["ts"] != ts
                or not {
                    "pool_id",
                    "candle_index",
                    "side",
                    "price",
                    "pnl_usd",
                    "intent_id",
                    "position_id",
                    "detail",
                    "evidence",
                }.issubset(event)
                or event["side"] not in (None, "long", "short")
                or not _optional_number(event["price"])
                or not _optional_number(event["pnl_usd"])
                or not _optional_text(event["intent_id"])
                or not _optional_text(event["position_id"])
                or not isinstance(event["detail"], str)
            ):
                raise ReplayError("traceMismatch")
            pool_id = event.get("pool_id")
            if pool_id is not None and (
                not isinstance(pool_id, str) or pool_id not in inputs.candles
            ):
                raise ReplayError("traceMismatch")
            candle_index = event.get("candle_index")
            if candle_index is not None and (
                pool_id is None
                or not _integer(candle_index)
                or not 0 <= candle_index < next_indices[pool_id]
            ):
                raise ReplayError("traceMismatch")
            event_ids.add(event["id"])
        cursor, previous_ts = end, ts
    if cursor != len(events) or any(
        next_indices[pool_id] != len(bars) for pool_id, bars in inputs.candles.items()
    ):
        raise ReplayError("traceMismatch")


def _timeframe_seconds(manifest: Manifest) -> int:
    from strategy_lab.timeframes import Timeframe

    return Timeframe.parse(manifest.base_timeframe).seconds


def _validate_parity(
    run_id: str,
    trace: Document,
    result: Document,
    risk_events: Sequence[Mapping[str, Any]],
) -> None:
    """Reconcile recorded facts with stored output, without executing a strategy."""
    try:
        trades = [
            Trade(
                **{
                    **trade,
                    "side": PositionSide(trade["side"]),
                    "exit_reason": ExitReason(trade["exit_reason"]),
                }
            )
            for trade in result["trades"]
        ]
        inventory = [OpenPosition(**p) for p in result.get("open_positions", [])]
        metrics = compute_metrics(
            trades,
            [EquityPoint(**point) for point in result["equity"]],
            open_positions=inventory,
            initial_equity_usd=result["initial_equity_usd"],
            bars_in_market=result["bars_in_market"],
            total_bars=result["bars"],
            ambiguous_bars=result["ambiguous_bars"],
        )
        if canonical_json(asdict(metrics)) != canonical_json(result["metrics"]):
            raise ReplayError("resultMismatch")
        remaining = Counter(canonical_json(trade) for trade in result["trades"])
        reached: list[Document] = []
        recorded_risk: list[Document] = []
        risk_state = "ACTIVE"
        peak: float | None = None
        maximum_drawdown = 0.0
        for frame in trace["frames"]:
            for event in trace["events"][frame["event_start"] : frame["event_end"]]:
                evidence = event["evidence"]
                if not isinstance(evidence, dict):
                    raise ReplayError("traceMismatch")
                if event["kind"] in {"exit", "liquidation"}:
                    trade = evidence["trade"]
                    key = canonical_json(trade)
                    if remaining[key] <= 0 or any(
                        event[event_key] != trade[trade_key]
                        for event_key, trade_key in (
                            ("ts", "exit_ts"),
                            ("pool_id", "pool_id"),
                            ("candle_index", "exit_index"),
                            ("price", "exit_price"),
                            ("pnl_usd", "pnl_usd"),
                            ("side", "side"),
                            ("detail", "exit_reason"),
                        )
                    ):
                        raise ReplayError("resultMismatch")
                    if (event["kind"] == "liquidation") != (trade["exit_reason"] == "liquidation"):
                        raise ReplayError("resultMismatch")
                    remaining[key] -= 1
                    reached.append(trade)
                elif event["kind"] == "riskState":
                    risk = evidence["risk_event"]
                    if event["ts"] != risk["ts"] or event["pool_id"] != risk["pool_id"]:
                        raise ReplayError("resultMismatch")
                    recorded_risk.append({**risk, "run_id": run_id, "session_id": None})
                    if risk["state_after"] is not None:
                        risk_state = risk["state_after"]
            reached.sort(
                key=lambda trade: (
                    trade["exit_ts"],
                    trade["pool_id"],
                    trade["entry_ts"],
                    trade["entry_index"],
                )
            )
            account, positions = frame["account"], frame["positions"]
            value = account["equity_usd"]
            exposure = 0.0
            for position in positions:
                sign = PositionSide(position["side"]).sign
                quantity = position["quantity"]
                mark = position["mark_price"]
                exposure += sign * quantity * mark
                if (
                    quantity <= 0
                    or mark <= 0
                    or (
                        (mark - position["entry_price"]) * quantity * sign
                        != position["unrealised_pnl_usd"]
                    )
                ):
                    raise ReplayError("resultMismatch")
            if not math.isclose(exposure, account["position_usd"], abs_tol=1e-9) or (
                account["cash_usd"] + account["position_usd"] != value
            ):
                raise ReplayError("resultMismatch")
            peak = value if peak is None else max(peak, value)
            drawdown = (peak - value) / peak if peak > 0 else 0.0
            maximum_drawdown = max(maximum_drawdown, drawdown)
            expected = {
                "realised_pnl_usd": sum(trade["pnl_usd"] for trade in reached),
                "unrealised_pnl_usd": sum(position["unrealised_pnl_usd"] for position in positions),
                "return_fraction": (value - result["initial_equity_usd"])
                / result["initial_equity_usd"],
                "drawdown_fraction": drawdown,
                "max_drawdown_fraction": maximum_drawdown,
                "completed_trades": len(reached),
                "wins": sum(trade["pnl_usd"] > 0 for trade in reached),
                "losses": sum(trade["pnl_usd"] < 0 for trade in reached),
                "liquidations": sum(trade["exit_reason"] == "liquidation" for trade in reached),
                "risk_state": risk_state,
                **{
                    field: sum(trade[field] for trade in reached)
                    + sum(position[position_field] for position in positions)
                    for field, position_field in (
                        ("fees_usd", "entry_fees_usd"),
                        ("slippage_usd", "entry_slippage_usd"),
                        ("financing_usd", "financing_usd"),
                    )
                },
            }
            if any(account[key] != value for key, value in expected.items()):
                raise ReplayError("resultMismatch")
        if any(remaining.values()) or canonical_json(recorded_risk) != canonical_json(
            [dict(event) for event in risk_events]
        ):
            raise ReplayError("resultMismatch")
        final = trace["frames"][-1]
        if len(final["positions"]) != len(inventory):
            raise ReplayError("resultMismatch")
        by_pool = {p["pool_id"]: p for p in final["positions"]}
        for item in inventory:
            recorded = by_pool.pop(item.pool_id)
            if item.notional_usd != item.quantity * item.mark_price or any(
                recorded[key] != value
                for key, value in asdict(item).items()
                if key not in {"notional_usd", "planned_notional_usd"}
            ):
                raise ReplayError("resultMismatch")
        if "realised_pnl_usd" in result and (
            result["realised_pnl_usd"] != final["account"]["realised_pnl_usd"]
        ):
            raise ReplayError("resultMismatch")
        for account_key, metric_key in (
            ("equity_usd", "final_equity_usd"),
            ("return_fraction", "total_return"),
            ("max_drawdown_fraction", "max_drawdown_fraction"),
            ("fees_usd", "fees_usd"),
            ("slippage_usd", "slippage_usd"),
            ("financing_usd", "financing_usd"),
            ("completed_trades", "trade_count"),
            ("wins", "winning_trades"),
            ("losses", "losing_trades"),
            ("liquidations", "liquidation_count"),
        ):
            if final["account"][account_key] != result["metrics"][metric_key]:
                raise ReplayError("resultMismatch")
    except (KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, ReplayError):
            raise
        raise ReplayError("resultMismatch") from exc


def _validate_frame(
    frame: Document,
    equity: Document,
    inputs: ReplayInputs,
    next_indices: dict[str, int],
) -> None:
    account = frame.get("account")
    active = frame.get("active_candles")
    positions = frame.get("positions")
    samples = frame.get("indicator_values")
    if (
        not isinstance(account, dict)
        or not isinstance(active, list)
        or not active
        or len(active) > MAX_POOLS
        or not isinstance(positions, list)
        or not isinstance(samples, list)
        or not isinstance(equity, dict)
        or equity.get("ts") != frame["ts"]
    ):
        raise ReplayError("traceMismatch")
    for key in ("cash_usd", "position_usd", "equity_usd"):
        if account.get(key) != equity.get(key) or key not in account or key not in equity:
            raise ReplayError("resultMismatch")
    for key in (
        "cash_usd",
        "position_usd",
        "equity_usd",
        "realised_pnl_usd",
        "unrealised_pnl_usd",
        "return_fraction",
        "drawdown_fraction",
        "max_drawdown_fraction",
        "fees_usd",
        "slippage_usd",
        "financing_usd",
    ):
        value = account.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ReplayError("traceMismatch")
    for key in ("completed_trades", "wins", "losses", "liquidations"):
        if not _integer(account.get(key)) or account[key] < 0:
            raise ReplayError("traceMismatch")
    if not isinstance(account.get("risk_state"), str):
        raise ReplayError("traceMismatch")
    visited: set[str] = set()
    for item in active:
        if not isinstance(item, dict):
            raise ReplayError("traceMismatch")
        pool_id = item.get("pool_id")
        local_index = item.get("index")
        candle = item.get("candle")
        if (
            not isinstance(pool_id, str)
            or pool_id not in inputs.candles
            or pool_id in visited
            or not _integer(local_index)
            or local_index != next_indices[pool_id]
            or not 0 <= local_index < len(inputs.candles[pool_id])
            or not isinstance(candle, dict)
        ):
            raise ReplayError("candleMismatch")
        original = inputs.candles[pool_id][local_index]
        original_json = asdict(original)
        if not original_json.keys() <= candle.keys() or canonical_json(
            {key: candle[key] for key in original_json}
        ) != canonical_json(original_json):
            raise ReplayError("candleMismatch")
        if original.ts != frame["ts"]:
            raise ReplayError("candleMismatch")
        visited.add(pool_id)
        next_indices[pool_id] += 1
    for item in positions:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("pool_id"), str)
            or item["pool_id"] not in inputs.candles
            or not _optional_text(item.get("position_id"))
            or item.get("side") not in ("long", "short")
            or not _integer(item.get("entry_ts"))
            or not _integer(item.get("mark_ts"))
            or item["mark_ts"] > frame["ts"]
            or not all(
                _number(item.get(key))
                for key in (
                    "quantity",
                    "entry_price",
                    "mark_price",
                    "financing_usd",
                    "unrealised_pnl_usd",
                )
            )
            or not all(
                key in item and _optional_number(item[key])
                for key in ("stop_price", "target_price", "trailing_stop")
            )
        ):
            raise ReplayError("traceMismatch")
    for item in samples:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("pool_id"), str)
            or item["pool_id"] not in inputs.candles
            or not all(isinstance(item.get(key), str) for key in ("key", "name", "tf"))
            or not isinstance(item.get("parameters"), dict)
            or "component" not in item
            or not _optional_text(item["component"])
            or "value" not in item
            or not _optional_number(item["value"])
            or "known_at_ts" not in item
        ):
            raise ReplayError("traceMismatch")
        known_at = item.get("known_at_ts")
        if known_at is not None and (not _integer(known_at) or known_at > frame["close_ts"]):
            raise ReplayError("traceMismatch")


def _chunks(
    run_id: str, source_hash: str, trace: Document
) -> tuple[list[ReplayChunk], list[Document]]:
    chunks: list[ReplayChunk] = []
    index: list[Document] = []
    pending_frames: list[Document] = []
    pending_events: list[Document] = []
    pending_bytes = 0
    total_bytes = 0
    capture_hash = _hash(
        {
            "source_hash": source_hash,
            "recorder_version": trace.get("recorder_version", RECORDER_VERSION),
        }
    )

    def content() -> Document:
        return {
            "schema": "replay-frames-content/v1",
            "run_id": run_id,
            "source_hash": source_hash,
            "start": pending_frames[0]["frame_index"],
            "frames": pending_frames,
            "events": pending_events,
        }

    def publish() -> None:
        nonlocal total_bytes
        document = content()
        text = canonical_json(document)
        size = len(text.encode())
        if size > MAX_CHUNK_BYTES:
            raise ReplayError("tooLarge")
        number = len(chunks)
        start = pending_frames[0]["frame_index"]
        end = pending_frames[-1]["frame_index"] + 1
        chunks.append(ReplayChunk(number, start, end, text))
        index.append(
            {
                "index": number,
                "start_frame": start,
                "end_frame": end,
                "start_seq": pending_frames[0]["event_start"],
                "end_seq": pending_frames[-1]["event_end"],
                "hash": _digest(text),
                "bytes": size,
            }
        )
        total_bytes += size
        if total_bytes > MAX_DECODED_BYTES:
            raise ReplayError("tooLarge")

    for frame in trace["frames"]:
        events = [
            {**event, "id": f"{capture_hash}:{event['seq']}"}
            for event in trace["events"][frame["event_start"] : frame["event_end"]]
        ]
        # Reserve enough for the fixed chunk identity, commas and array brackets.
        size = len(canonical_json(frame)) + len(canonical_json(events)) + 512
        if len(events) > MAX_CHUNK_EVENTS or size > MAX_CHUNK_BYTES:
            raise ReplayError("tooLarge")
        if pending_frames and (
            len(pending_frames) == MAX_CHUNK_FRAMES
            or len(pending_events) + len(events) > MAX_CHUNK_EVENTS
            or pending_bytes + size > MAX_CHUNK_BYTES
        ):
            publish()
            pending_frames, pending_events, pending_bytes = [], [], 0
        pending_frames.append(frame)
        pending_events.extend(events)
        pending_bytes += size
    if pending_frames:
        publish()
    return chunks, index


class ReplayStore:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection

    def save(self, run_id: str, artifact: ReplayArtifact) -> None:
        """Participate in RunStore's transaction; never commit a partial sidecar."""
        if not self._db.in_transaction:
            raise ValueError("A replay must be saved in its run transaction")
        if artifact.descriptor.get("run_id") != run_id:
            raise ReplayError("traceMismatch")
        self._db.execute(
            "INSERT INTO replay_artifacts (run_id, artifact_hash, descriptor_json) "
            "VALUES (?, ?, ?)",
            (run_id, artifact.descriptor["artifact_hash"], canonical_json(artifact.descriptor)),
        )
        self._db.executemany(
            "INSERT INTO replay_chunks (run_id, chunk_index, start_frame, end_frame, payload_json) "
            "VALUES (?, ?, ?, ?, ?)",
            [
                (run_id, chunk.index, chunk.start_frame, chunk.end_frame, chunk.text)
                for chunk in artifact.chunks
            ],
        )

    def descriptor(self, run_id: str) -> Document:
        """Caller has already authorised the run and opened a read transaction."""
        if not self._db.in_transaction:
            raise ValueError("Replay reads require a consistent transaction")
        row = self._db.execute(
            "SELECT artifact_hash, descriptor_json FROM replay_artifacts WHERE run_id = ? "
            "AND length(CAST(descriptor_json AS BLOB)) <= ?",
            (run_id, MAX_DESCRIPTOR_BYTES),
        ).fetchone()
        if row is None:
            exists = self._db.execute(
                "SELECT 1 FROM replay_artifacts WHERE run_id = ?", (run_id,)
            ).fetchone()
            if exists is not None:
                raise ReplayError("tooLarge")
            source = self._db.execute(
                "SELECT manifest_json FROM runs WHERE id = ? "
                "AND length(CAST(manifest_json AS BLOB)) <= ?",
                (run_id, MAX_DESCRIPTOR_BYTES),
            ).fetchone()
            if source is None:
                raise ReplayError("resultMismatch")
            try:
                manifest = Manifest.from_json(str(source["manifest_json"]))
                return _descriptor(run_id, manifest, binding=None, reason="notRecorded")
            except (ValueError, RuntimeError) as exc:
                raise ReplayError("resultMismatch") from exc
        try:
            descriptor = json.loads(str(row["descriptor_json"]))
            _strict_json(descriptor)
            if not isinstance(descriptor, dict):
                raise ReplayError("traceMismatch")
            identity = {key: value for key, value in descriptor.items() if key != "artifact_hash"}
            if (
                descriptor.get("schema") != "replay/v1"
                or descriptor.get("run_id") != run_id
                or descriptor.get("artifact_hash") != row["artifact_hash"]
                or _hash(identity) != row["artifact_hash"]
            ):
                raise ReplayError("traceMismatch")
            _validate_descriptor(descriptor)
            self._check_source(run_id, descriptor)
            return descriptor
        except (ValueError, KeyError, TypeError, RecursionError) as exc:
            if isinstance(exc, ReplayError):
                raise
            raise ReplayError("traceMismatch") from exc

    def frames(
        self, run_id: str, *, artifact_hash: str, start: int = 0, limit: int = MAX_CHUNK_FRAMES
    ) -> Document:
        page, _ = self._frames(run_id, artifact_hash=artifact_hash, start=start, limit=limit)
        return page

    def frame_bytes(
        self, run_id: str, *, artifact_hash: str, start: int = 0, limit: int = MAX_CHUNK_FRAMES
    ) -> bytes:
        """Deliver the sealed content bytes, not a JSON round-trip of its numbers."""
        _, text = self._frames(run_id, artifact_hash=artifact_hash, start=start, limit=limit)
        return text.encode("utf-8")

    def _frames(
        self, run_id: str, *, artifact_hash: str, start: int, limit: int
    ) -> tuple[Document, str]:
        if type(start) is not int or start < 0 or type(limit) is not int or not 1 <= limit <= 256:
            raise ReplayError("invalidRange")
        descriptor = self.descriptor(run_id)
        if descriptor["status"] != "ready":
            raise ReplayError(descriptor["reason"])
        if descriptor["artifact_hash"] != artifact_hash:
            raise ReplayError("artifactMismatch")
        expected = next(
            (chunk for chunk in descriptor["chunks"] if chunk["start_frame"] == start), None
        )
        if expected is None or expected["end_frame"] - start > limit:
            raise ReplayError("invalidRange")
        row = self._db.execute(
            "SELECT payload_json, chunk_index, end_frame FROM replay_chunks "
            "WHERE run_id = ? AND start_frame = ? AND end_frame <= ? "
            "AND length(CAST(payload_json AS BLOB)) <= ? LIMIT 1",
            (run_id, start, start + limit, MAX_CHUNK_BYTES),
        ).fetchone()
        if row is None:
            raise ReplayError("traceMismatch")
        text = str(row["payload_json"])
        if (
            _digest(text) != expected["hash"]
            or len(text.encode()) != expected["bytes"]
            or row["chunk_index"] != expected["index"]
            or row["end_frame"] != expected["end_frame"]
        ):
            raise ReplayError("traceMismatch")
        try:
            content = json.loads(text)
            _strict_json(content)
            if (
                content["schema"] != "replay-frames-content/v1"
                or content["run_id"] != run_id
                or content["start"] != start
                or content["source_hash"] != _hash(descriptor["source_binding"])
                or len(content["frames"]) != expected["end_frame"] - start
                or len(content["events"]) != expected["end_seq"] - expected["start_seq"]
                or len(content["events"]) > MAX_CHUNK_EVENTS
            ):
                raise ReplayError("traceMismatch")
        except (ValueError, KeyError, TypeError, RecursionError) as exc:
            raise ReplayError("traceMismatch") from exc
        end = expected["end_frame"]
        complete = end == descriptor["frame_count"]
        page = {
            "schema": "replay-frames/v1",
            "run_id": run_id,
            "artifact_hash": artifact_hash,
            "source_hash": content["source_hash"],
            "start": start,
            "next_start": None if complete else end,
            "complete": complete,
            "frames": content["frames"],
            "events": content["events"],
            "chunk_hash": expected["hash"],
        }
        return page, text

    def _check_source(self, run_id: str, descriptor: Document) -> None:
        sizes = self._db.execute(
            "SELECT length(CAST(manifest_json AS BLOB)) AS manifest_bytes, "
            "length(CAST(result_json AS BLOB)) AS result_bytes FROM runs WHERE id = ?",
            (run_id,),
        ).fetchone()
        risk_sizes = self._db.execute(
            "SELECT COUNT(*) AS rows, "
            "COALESCE(SUM(length(CAST(payload_json AS BLOB))), 0) AS bytes, "
            "COALESCE(MAX(length(CAST(payload_json AS BLOB))), 0) AS largest "
            "FROM risk_events WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        if sizes is None or sizes["result_bytes"] is None:
            raise ReplayError("resultMismatch")
        if (
            sizes["manifest_bytes"] > MAX_DESCRIPTOR_BYTES
            or sizes["result_bytes"] > MAX_DECODED_BYTES
            or risk_sizes["rows"] > MAX_EVENTS
            or risk_sizes["bytes"] > MAX_DECODED_BYTES
            or risk_sizes["largest"] > MAX_CHUNK_BYTES
        ):
            raise ReplayError("tooLarge")
        binding: dict[str, str] = {}
        queries = (
            (
                "manifest_document_hash",
                "SELECT substr(CAST(manifest_json AS BLOB), ?, ?) AS fragment "
                "FROM runs WHERE id = ?",
                sizes["manifest_bytes"],
            ),
            (
                "result_payload_hash",
                "SELECT substr(CAST(result_json AS BLOB), ?, ?) AS fragment FROM runs WHERE id = ?",
                sizes["result_bytes"],
            ),
        )
        for name, query, size in queries:
            digest = hashlib.sha256()
            for offset in range(1, size + 1, MAX_CHUNK_BYTES):
                fragment = self._db.execute(query, (offset, MAX_CHUNK_BYTES, run_id)).fetchone()
                digest.update(bytes(fragment["fragment"]))
            binding[name] = digest.hexdigest()
        digest = hashlib.sha256(b"[")
        for index, row in enumerate(
            self._db.execute(
                "SELECT seq, payload_json FROM risk_events WHERE run_id = ? ORDER BY seq LIMIT ?",
                (run_id, MAX_EVENTS + 1),
            )
        ):
            if index != row["seq"]:
                raise ReplayError("resultMismatch")
            if index:
                digest.update(b",")
            digest.update(str(row["payload_json"]).encode())
        digest.update(b"]")
        binding["risk_log_hash"] = digest.hexdigest()
        if descriptor.get("source_binding") != binding:
            raise ReplayError("resultMismatch")
