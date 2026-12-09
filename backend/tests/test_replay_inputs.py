"""Exact input snapshots use only a temporary synthetic SQLite candle cache."""

from __future__ import annotations

import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest

from helpers import make_manifest
from strategy_lab.engine.replay_inputs import (
    MAX_CANDLES,
    ReplayInputError,
    admission_reason,
    capture_inputs,
    read_inputs,
)
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import candle_checksum
from strategy_lab.ingest.models import Candle, Timeframe
from strategy_lab.store import connect


def test_reader_returns_more_than_generic_chart_limit_without_downsampling(
    connection: sqlite3.Connection,
) -> None:
    # given
    bars = [Candle(index * 900, 9.0, 9.0, 9.0, 9.0, 100.0, 8) for index in range(6001)]
    connection.execute("BEGIN")
    CandleCache(connection).upsert_candles("pool-1", Timeframe.M15, bars)
    connection.execute("COMMIT")
    manifest = make_manifest(
        candle_hashes={"pool-1:15m": candle_checksum(bars)},
        window_start=0,
        window_end=bars[-1].ts + 900,
    )
    connection.execute("BEGIN")
    # when
    try:
        captured = read_inputs(connection, manifest)
    finally:
        connection.execute("ROLLBACK")
    # then
    assert list(captured.candles["pool-1"]) == bars


def test_per_pool_bounds_exclude_later_append_inside_global_portfolio_window(
    connection: sqlite3.Connection,
) -> None:
    # given
    original = [Candle(index * 900, 9.0, 9.0, 9.0, 9.0, 100.0) for index in range(3)]
    cache = CandleCache(connection)
    cache.upsert_candles("pool-1", Timeframe.M15, original)
    cache.upsert_candles("pool-1", Timeframe.M15, [replace(original[-1], ts=2700)])
    manifest = make_manifest(
        candle_hashes={"pool-1:15m": candle_checksum(original)},
        window_start=0,
        window_end=9000,
        validation={"candles": {"pool-1": {"rows": 3, "first_ts": 0, "last_ts": 1800}}},
    )
    connection.execute("BEGIN")
    # when
    try:
        captured = read_inputs(connection, manifest)
    finally:
        connection.execute("ROLLBACK")
    # then
    assert list(captured.candles["pool-1"]) == original


def test_later_insert_into_original_gap_refuses_checksum_instead_of_repairing(
    connection: sqlite3.Connection,
) -> None:
    # given
    bars = [Candle(0, 9.0, 9.0, 9.0, 9.0, 100.0), Candle(1800, 9.0, 9.0, 9.0, 9.0, 100.0, 1)]
    cache = CandleCache(connection)
    cache.upsert_candles("pool-1", Timeframe.M15, bars)
    manifest = make_manifest(
        candle_hashes={"pool-1:15m": candle_checksum(bars)}, window_start=0, window_end=2700
    )
    cache.upsert_candles("pool-1", Timeframe.M15, [replace(bars[0], ts=900)])
    connection.execute("BEGIN")
    # when / then
    try:
        with pytest.raises(ReplayInputError, match="candleMismatch"):
            read_inputs(connection, manifest)
    finally:
        connection.execute("ROLLBACK")


def test_reader_never_changes_flags_or_cached_rows(connection: sqlite3.Connection) -> None:
    # given
    bars = [Candle(0, 9.0, 9.0, 9.0, 9.0, 0.0, 14)]
    CandleCache(connection).upsert_candles("pool-1", Timeframe.M15, bars)
    manifest = make_manifest(
        candle_hashes={"pool-1:15m": candle_checksum(bars)}, window_start=0, window_end=900
    )
    changes = connection.total_changes
    connection.execute("BEGIN")
    # when
    try:
        source = read_inputs(connection, manifest)
    finally:
        connection.execute("ROLLBACK")
    # then
    assert source.candles["pool-1"][0].flags == 14
    assert connection.total_changes == changes


def test_timeframe_key_mismatch_refuses_even_when_checksum_matches() -> None:
    # given
    bars = [Candle(0, 9.0, 9.0, 9.0, 9.0, 100.0)]
    manifest = make_manifest(candle_hashes={"pool-1:1h": candle_checksum(bars)})
    # when / then
    with pytest.raises(ReplayInputError, match="candleMismatch"):
        capture_inputs(manifest, {"pool-1": bars})


def test_missing_source_does_not_attempt_ingestion(connection: sqlite3.Connection) -> None:
    # given
    connection.execute("BEGIN")
    # when / then
    try:
        with pytest.raises(ReplayInputError, match="missingCandles"):
            read_inputs(connection, make_manifest())
    finally:
        connection.execute("ROLLBACK")


def test_empty_input_is_not_a_ready_no_trade_run() -> None:
    # given / when / then
    assert admission_reason({"pool-1": []}) == "emptyRun"


def test_admission_caps_apply_to_total_candles_not_to_each_pool() -> None:
    # given
    bar = Candle(0, 9.0, 9.0, 9.0, 9.0, 100.0)
    half = [bar] * (MAX_CANDLES // 2 + 1)
    # when / then
    assert admission_reason({"a": half, "b": half}) == "tooLarge"


def test_reader_stops_at_total_sql_limit_before_checksum_or_copy(
    connection: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    bars = [Candle(index * 900, 9.0, 9.0, 9.0, 9.0, 100.0) for index in range(5)]
    CandleCache(connection).upsert_candles("pool-1", Timeframe.M15, bars)
    monkeypatch.setattr("strategy_lab.engine.replay_inputs.MAX_CANDLES", 4)
    manifest = make_manifest(window_start=0, window_end=10_000)
    connection.execute("BEGIN")
    # when / then
    try:
        with pytest.raises(ReplayInputError, match="tooLarge"):
            read_inputs(connection, manifest)
    finally:
        connection.execute("ROLLBACK")


def test_capture_copies_input_membership_and_does_not_guess_data_origin() -> None:
    # given
    bars = [Candle(0, 9.0, 9.0, 9.0, 9.0, 100.0)]
    manifest = make_manifest(candle_hashes={"pool-1:15m": candle_checksum(bars)})
    # when
    source = capture_inputs(manifest, {"pool-1": bars})
    bars.append(replace(bars[0], ts=900))
    # then
    assert len(source.candles["pool-1"]) == 1 and source.data_origin == "unknown"


@pytest.mark.parametrize("as_string", [False, True])
def test_read_only_connect_never_creates_missing_parent_directories(
    tmp_path: Path, as_string: bool
) -> None:
    # given
    missing = tmp_path / "does-not-exist" / "source.sqlite"
    # when
    with pytest.raises((sqlite3.Error, FileNotFoundError)):
        connect(str(missing) if as_string else missing, read_only=True)
    # then
    assert not missing.parent.exists()


def test_read_only_connection_refuses_writes_and_does_not_migrate(tmp_path: Path) -> None:
    # given
    path = tmp_path / "source.sqlite"
    original = sqlite3.connect(path)
    original.execute("CREATE TABLE marker (value TEXT)")
    original.close()
    readonly = connect(path, read_only=True)
    # when / then
    try:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            readonly.execute("INSERT INTO marker VALUES ('bad')")
        tables = [
            tuple(row)
            for row in readonly.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        ]
        assert tables == [("marker",)]
    finally:
        readonly.close()
