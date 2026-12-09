"""Synthetic protocol fixtures exercise storage, not invented engine observations."""

from __future__ import annotations

import copy
import hashlib
import json
import sqlite3
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

import pytest

from helpers import make_manifest, simple_strategy, trending_bars
from strategy_lab.engine.loop import PoolSpec, run_backtest
from strategy_lab.engine.manifest import Manifest
from strategy_lab.engine.replay_inputs import ReplayInputs, capture_inputs
from strategy_lab.engine.replaystore import (
    MAX_CHUNK_BYTES,
    MAX_CHUNK_EVENTS,
    ReplayError,
    ReplayStore,
    canonical_json,
    prepare_artifact,
)
from strategy_lab.engine.report import result_payload
from strategy_lab.engine.runner import portfolio_run, single_pool_run
from strategy_lab.engine.runstore import RunExists, RunStore
from strategy_lab.ingest.client import candle_checksum
from strategy_lab.ingest.models import Candle
from strategy_lab.store import connect


def replay_case(
    count: int = 20, *, events_per_frame: int = 1, pool_id: str = "synthetic-pool"
) -> tuple[Manifest, dict[str, Any], ReplayInputs, dict[str, Any]]:
    """Flat no-trade engine output plus a labelled synthetic storage-protocol trace."""
    bars = [Candle(index * 900, 9.0, 9.5, 8.5, 9.0, 10_000.0) for index in range(count)]
    strategy = simple_strategy(entry_above=1e9)
    result = run_backtest(strategy, bars, pool_id=pool_id)
    payload = result_payload(result)
    manifest = make_manifest(
        engine_version=result.engine_version,
        strategy_document=strategy.canonical(),
        strategy_hash=strategy.strategy_hash(),
        result_hash=result.result_hash(),
        candle_hashes={f"{pool_id}:15m": candle_checksum(bars)},
        allocation={"mode": "single-pool", "pool_ids": [pool_id]},
        window_start=bars[0].ts,
        window_end=bars[-1].ts + 900,
        validation={
            "candles": {pool_id: {"rows": count, "first_ts": bars[0].ts, "last_ts": bars[-1].ts}}
        },
    )
    source = capture_inputs(manifest, {pool_id: bars}, data_origin="synthetic")
    events: list[dict[str, Any]] = []
    frames: list[dict[str, Any]] = []
    for index, bar in enumerate(bars):
        start = len(events)
        for _ in range(events_per_frame):
            seq = len(events)
            events.append(
                {
                    "id": f"synthetic-protocol-event:{seq}",
                    "seq": seq,
                    "frame_index": index,
                    "ts": bar.ts,
                    "pool_id": pool_id,
                    "candle_index": index,
                    "phase": "syntheticProtocolFixture",
                    "kind": "syntheticProtocolFixture",
                    "side": None,
                    "price": None,
                    "pnl_usd": None,
                    "intent_id": None,
                    "position_id": None,
                    "detail": "Synthetic protocol fixture, not an engine observation",
                    "evidence": {"synthetic_protocol_fixture": True},
                }
            )
        frames.append(
            {
                "frame_index": index,
                "ts": bar.ts,
                "close_ts": bar.ts + 900,
                "active_candles": [{"pool_id": pool_id, "index": index, "candle": asdict(bar)}],
                "account": {
                    "cash_usd": 10_000.0,
                    "position_usd": 0.0,
                    "equity_usd": 10_000.0,
                    "realised_pnl_usd": 0.0,
                    "unrealised_pnl_usd": 0.0,
                    "return_fraction": 0.0,
                    "drawdown_fraction": 0.0,
                    "max_drawdown_fraction": 0.0,
                    "fees_usd": 0.0,
                    "slippage_usd": 0.0,
                    "financing_usd": 0.0,
                    "completed_trades": 0,
                    "wins": 0,
                    "losses": 0,
                    "liquidations": 0,
                    "risk_state": "ACTIVE",
                },
                "positions": [],
                "event_start": start,
                "event_end": len(events),
                "indicator_values": [],
            }
        )
    return (
        manifest,
        payload,
        source,
        {"schema": "replay-trace/v1", "frames": frames, "events": events, "indicators": []},
    )


def save_case(
    connection: sqlite3.Connection,
    *,
    run_id: str = "run_replay",
    count: int = 20,
    events_per_frame: int = 1,
    owner: str | None = None,
) -> dict[str, Any]:
    manifest, result, source, trace = replay_case(count, events_per_frame=events_per_frame)
    RunStore(connection).save(
        run_id, manifest, result, owner=owner, replay_trace=trace, replay_source=source
    )
    return trace


def descriptor(connection: sqlite3.Connection, run_id: str = "run_replay") -> dict[str, Any]:
    connection.execute("BEGIN")
    try:
        return ReplayStore(connection).descriptor(run_id)
    finally:
        connection.execute("ROLLBACK")


def test_sidecar_keeps_legacy_manifest_payload_and_hash_bytes_unchanged(
    connection: sqlite3.Connection,
) -> None:
    # given
    manifest, result, source, trace = replay_case()
    store = RunStore(connection)
    store.save("run_without", manifest, result)
    # when
    store.save("run_with", manifest, result, replay_trace=trace, replay_source=source)
    rows = connection.execute(
        "SELECT manifest_json, result_json, result_hash FROM runs ORDER BY id"
    ).fetchall()
    # then
    assert tuple(rows[0]) == tuple(rows[1])


def test_chunks_preserve_every_full_frame_and_event_exactly(connection: sqlite3.Connection) -> None:
    # given
    trace = save_case(connection, count=600)
    info = descriptor(connection)
    restored_frames: list[dict[str, Any]] = []
    restored_events: list[dict[str, Any]] = []
    # when
    connection.execute("BEGIN")
    try:
        for chunk in info["chunks"]:
            page = ReplayStore(connection).frames(
                "run_replay", artifact_hash=info["artifact_hash"], start=chunk["start_frame"]
            )
            content = {
                "schema": "replay-frames-content/v1",
                "run_id": page["run_id"],
                "source_hash": page["source_hash"],
                "start": page["start"],
                "frames": page["frames"],
                "events": page["events"],
            }
            assert hashlib.sha256(canonical_json(content).encode()).hexdigest() == chunk["hash"]
            assert page["chunk_hash"] == chunk["hash"]
            restored_frames.extend(page["frames"])
            restored_events.extend(page["events"])
        assert page["complete"] is True and page["next_start"] is None
    finally:
        connection.execute("ROLLBACK")
    # then
    source_hash = hashlib.sha256(canonical_json(info["source_binding"]).encode()).hexdigest()
    capture_hash = hashlib.sha256(
        canonical_json(
            {"source_hash": source_hash, "recorder_version": info["recorder_version"]}
        ).encode()
    ).hexdigest()
    assert (restored_frames, restored_events) == (
        trace["frames"],
        [{**event, "id": f"{capture_hash}:{event['seq']}"} for event in trace["events"]],
    )


def test_chunk_event_and_decoded_byte_caps_are_both_respected(
    connection: sqlite3.Connection,
) -> None:
    # given
    save_case(connection, count=300, events_per_frame=20)
    # when
    info = descriptor(connection)
    # then
    assert all(
        chunk["end_seq"] - chunk["start_seq"] <= MAX_CHUNK_EVENTS
        and chunk["end_frame"] - chunk["start_frame"] <= 256
        and chunk["bytes"] <= MAX_CHUNK_BYTES
        for chunk in info["chunks"]
    )


def test_injected_chunk_failure_rolls_back_run_and_every_auxiliary_table(
    connection: sqlite3.Connection,
) -> None:
    # given
    connection.execute(
        "CREATE TRIGGER fail_replay BEFORE INSERT ON replay_chunks "
        "BEGIN SELECT RAISE(ABORT, 'synthetic injected failure'); END"
    )
    # when
    with pytest.raises(RunExists):
        save_case(connection)
    # then
    assert all(
        connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0  # noqa: S608
        for table in (
            "runs",
            "trades",
            "equity_points",
            "intents",
            "risk_events",
            "replay_artifacts",
            "replay_chunks",
        )
    )


def test_same_capture_identity_produces_identical_artifact_bytes() -> None:
    # given
    manifest, result, source, trace = replay_case()
    # when
    first = prepare_artifact("run_same", manifest, result, [], trace=trace, inputs=source)
    second = prepare_artifact("run_same", manifest, result, [], trace=trace, inputs=source)
    # then
    assert first == second


@pytest.mark.parametrize("field", ["equity_usd", "fees_usd"])
def test_all_non_finite_trace_numbers_are_refused_before_writing(
    connection: sqlite3.Connection, field: str
) -> None:
    # given
    manifest, result, source, trace = replay_case()
    trace["frames"][0]["account"][field] = float("nan")
    # when
    with pytest.raises(ReplayError, match="traceMismatch"):
        RunStore(connection).save(
            "run_bad", manifest, result, replay_trace=trace, replay_source=source
        )
    # then
    assert RunStore(connection).get("run_bad") is None


@pytest.mark.parametrize("corruption", ["sequence", "frame", "range", "pool", "candle", "knownAt"])
def test_shape_or_source_corruption_cannot_be_published(corruption: str) -> None:
    # given
    manifest, result, source, trace = replay_case()
    if corruption == "sequence":
        trace["events"][1]["seq"] = 0
    elif corruption == "frame":
        trace["events"][1]["frame_index"] = 0
    elif corruption == "range":
        trace["frames"][1]["event_start"] = 0
    elif corruption == "pool":
        trace["frames"][0]["active_candles"][0]["pool_id"] = "foreign"
    elif corruption == "candle":
        trace["frames"][0]["active_candles"][0]["candle"]["flags"] = 8
    else:
        trace["frames"][0]["indicator_values"] = [
            {"pool_id": "synthetic-pool", "known_at_ts": 901, "value": 1.0}
        ]
    # when / then
    with pytest.raises(ReplayError, match=r"traceMismatch|candleMismatch"):
        prepare_artifact("run_bad", manifest, result, [], trace=trace, inputs=source)


def test_recorder_extension_fields_survive_without_changing_their_values() -> None:
    # given
    manifest, result, source, trace = replay_case()
    trace["extra_metadata"] = {"detail": "synthetic \u202e<label>"}
    trace["frames"][0]["extra_frame"] = {"fact": 1}
    # when
    artifact = prepare_artifact("run_extra", manifest, result, [], trace=trace, inputs=source)
    # then
    assert artifact.descriptor["trace_metadata"]["extra_metadata"] == trace["extra_metadata"]
    assert json.loads(artifact.chunks[0].text)["frames"][0] == trace["frames"][0]


@pytest.mark.parametrize("size", ["events", "bytes", "total"])
def test_oversize_trace_keeps_run_output_but_never_claims_ready(
    connection: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch, size: str
) -> None:
    # given
    manifest, result, source, trace = replay_case(events_per_frame=4097 if size == "events" else 1)
    if size == "bytes":
        trace["events"][0]["detail"] = "x" * MAX_CHUNK_BYTES
    if size == "total":
        monkeypatch.setattr("strategy_lab.engine.replaystore.MAX_DECODED_BYTES", 10_000)
    original = copy.deepcopy(result)
    # when
    RunStore(connection).save(
        "run_large", manifest, result, replay_trace=trace, replay_source=source
    )
    # then
    row = connection.execute(
        "SELECT descriptor_json FROM replay_artifacts WHERE run_id = 'run_large'"
    ).fetchone()
    assert json.loads(row[0])["reason"] == "tooLarge"
    assert json.loads(row[0])["status"] == "unavailable"
    stored = RunStore(connection).get("run_large")
    assert stored is not None and stored.result == original
    assert connection.execute("SELECT COUNT(*) FROM replay_chunks").fetchone()[0] == 0


@pytest.mark.parametrize("target", ["metric", "risk", "manifest"])
def test_every_source_document_is_bound_even_when_legacy_result_hash_stays_the_same(
    connection: sqlite3.Connection, target: str
) -> None:
    # given
    save_case(connection)
    row = connection.execute("SELECT result_json, manifest_json FROM runs").fetchone()
    if target == "metric":
        changed = json.loads(row["result_json"])
        changed["metrics"]["fees_usd"] = 123
        connection.execute("UPDATE runs SET result_json = ?", (json.dumps(changed),))
    elif target == "risk":
        connection.execute(
            "INSERT INTO risk_events (run_id, seq, payload_json) VALUES ('run_replay', 0, '{}')"
        )
    else:
        changed = json.loads(row["manifest_json"])
        changed["finished_at"] += 1
        connection.execute("UPDATE runs SET manifest_json = ?", (json.dumps(changed),))
    # when / then
    with pytest.raises(ReplayError, match="resultMismatch"):
        descriptor(connection)


def test_descriptor_tampering_is_detected(connection: sqlite3.Connection) -> None:
    # given
    save_case(connection)
    connection.execute("DROP TRIGGER replay_artifacts_no_update")
    connection.execute("UPDATE replay_artifacts SET descriptor_json = '{}' ")
    # when / then
    with pytest.raises(ReplayError, match="traceMismatch"):
        descriptor(connection)


def test_chunk_tampering_is_detected(connection: sqlite3.Connection) -> None:
    # given
    save_case(connection)
    info = descriptor(connection)
    connection.execute("DROP TRIGGER replay_chunks_no_update")
    connection.execute("UPDATE replay_chunks SET payload_json = '{}' ")
    connection.execute("BEGIN")
    # when / then
    try:
        with pytest.raises(ReplayError, match="traceMismatch"):
            ReplayStore(connection).frames("run_replay", artifact_hash=info["artifact_hash"])
    finally:
        connection.execute("ROLLBACK")


@pytest.mark.parametrize("table", ["replay_chunks", "replay_artifacts"])
def test_database_refuses_sidecar_replacement(connection: sqlite3.Connection, table: str) -> None:
    # given
    save_case(connection)
    # when / then
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        connection.execute(f"DELETE FROM {table}")  # noqa: S608 - fixed parametrised table allowlist


def test_shared_cache_changes_cannot_change_the_saved_replay(
    connection: sqlite3.Connection,
) -> None:
    # given
    trace = save_case(connection)
    info = descriptor(connection)
    connection.execute("DELETE FROM candles")
    connection.execute("BEGIN")
    # when
    try:
        page = ReplayStore(connection).frames("run_replay", artifact_hash=info["artifact_hash"])
    finally:
        connection.execute("ROLLBACK")
    # then
    assert page["frames"] == trace["frames"]


@pytest.mark.parametrize("start,limit", [(-1, 256), (1, 256), (0, 1), (0, 257), (0, 0)])
def test_invalid_or_partial_chunk_ranges_are_refused(
    connection: sqlite3.Connection, start: int, limit: int
) -> None:
    # given
    save_case(connection)
    info = descriptor(connection)
    connection.execute("BEGIN")
    # when / then
    try:
        with pytest.raises(ReplayError, match="invalidRange"):
            ReplayStore(connection).frames(
                "run_replay", artifact_hash=info["artifact_hash"], start=start, limit=limit
            )
    finally:
        connection.execute("ROLLBACK")


def test_hash_from_another_run_does_not_authorise_or_select_a_chunk(
    connection: sqlite3.Connection,
) -> None:
    # given
    save_case(connection)
    save_case(connection, run_id="run_other")
    other = descriptor(connection, "run_other")
    connection.execute("BEGIN")
    # when / then
    try:
        with pytest.raises(ReplayError, match="artifactMismatch"):
            ReplayStore(connection).frames("run_replay", artifact_hash=other["artifact_hash"])
    finally:
        connection.execute("ROLLBACK")


def test_migration_adds_only_sidecar_tables_and_keeps_legacy_rows_byte_identical(
    tmp_path: Path,
) -> None:
    # given
    path = tmp_path / "legacy.sqlite"
    connection = connect(path)
    manifest, result, _, _ = replay_case()
    RunStore(connection).save("run_legacy", manifest, result)
    for trigger in (
        "replay_chunks_no_update",
        "replay_chunks_no_delete",
        "replay_artifacts_no_update",
        "replay_artifacts_no_delete",
    ):
        connection.execute(f"DROP TRIGGER {trigger}")
    connection.execute("DROP TABLE replay_chunks")
    connection.execute("DROP TABLE replay_artifacts")
    before = tuple(connection.execute("SELECT * FROM runs").fetchone())
    connection.close()
    # when
    upgraded = connect(path)
    try:
        after = tuple(upgraded.execute("SELECT * FROM runs").fetchone())
        info = descriptor(upgraded, "run_legacy")
    finally:
        upgraded.close()
    # then
    assert after == before
    assert info["status"] == "unavailable" and info["reason"] == "notRecorded"


def test_source_capture_rejects_flags_that_no_longer_match() -> None:
    # given
    manifest, _, source, _ = replay_case()
    bars = list(source.candles["synthetic-pool"])
    bars[0] = replace(bars[0], flags=8)
    # when / then
    with pytest.raises(ValueError, match="candleMismatch"):
        capture_inputs(manifest, {"synthetic-pool": bars})


def test_runner_records_primary_only_and_preserves_entire_untraced_outcome(
    connection: sqlite3.Connection,
) -> None:
    # given
    bars = trending_bars()
    # when
    traced = single_pool_run(
        strategy=simple_strategy(),
        pool_id="synthetic-pool",
        candles=bars,
        store=RunStore(connection),
        code_state=("e" * 40, False),
        clock=lambda: 1_700_000_000,
        nonce="with",
        data_origin="synthetic",
    )
    untraced = single_pool_run(
        strategy=simple_strategy(),
        pool_id="synthetic-pool",
        candles=bars,
        store=RunStore(connection),
        code_state=("e" * 40, False),
        clock=lambda: 1_700_000_000,
        nonce="without",
        record_replay=False,
    )
    info = descriptor(connection, traced.run_id)
    disabled = descriptor(connection, untraced.run_id)
    # then
    assert traced.manifest == untraced.manifest
    assert traced.payload == untraced.payload
    assert traced.risk_events == untraced.risk_events
    assert info["frame_count"] == len(bars)
    assert info["final_metrics"] == traced.payload["metrics"]
    assert disabled["reason"] == "notRecorded"


def test_portfolio_runner_records_exact_irregular_shared_timeline(
    connection: sqlite3.Connection,
) -> None:
    # given
    bars = trending_bars()
    pools = (
        PoolSpec("synthetic-a", tuple(bars)),
        PoolSpec("synthetic-b", tuple(bars[::2])),
    )
    # when
    outcome = portfolio_run(
        strategy=simple_strategy(),
        pools=pools,
        store=RunStore(connection),
        code_state=("e" * 40, False),
        clock=lambda: 1_700_000_000,
    )
    info = descriptor(connection, outcome.run_id)
    connection.execute("BEGIN")
    try:
        page = ReplayStore(connection).frames(outcome.run_id, artifact_hash=info["artifact_hash"])
    finally:
        connection.execute("ROLLBACK")
    # then
    assert info["data_origin"] == "unknown"
    assert [frame["ts"] for frame in page["frames"]] == sorted(
        {bar.ts for pool in pools for bar in pool.candles}
    )
    assert page["frames"][-1]["account"]["equity_usd"] == outcome.result.metrics.final_equity_usd


def test_pre_execution_admission_budget_skips_recording_without_changing_run(
    connection: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    monkeypatch.setattr("strategy_lab.engine.replay_inputs.MAX_CANDLES", 10)
    # when
    outcome = single_pool_run(
        strategy=simple_strategy(),
        pool_id="synthetic-pool",
        candles=trending_bars(),
        store=RunStore(connection),
        code_state=("e" * 40, False),
    )
    info = descriptor(connection, outcome.run_id)
    # then
    assert info["reason"] == "tooLarge"
    assert outcome.payload["result_hash"] == outcome.manifest.result_hash
