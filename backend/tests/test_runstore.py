from __future__ import annotations

import sqlite3
from typing import Any

import pytest

from helpers import make_manifest
from strategy_lab.engine.runstore import RunExists, RunStore


def payload(*, trade_count: int = 1, equity_count: int = 2, tag: str = "d") -> dict[str, Any]:
    return {
        "result_hash": tag * 64,
        "trades": [
            {"pool_id": "pool-1", "entry_ts": 900 * index, "pnl_usd": 1.5}
            for index in range(trade_count)
        ],
        "equity": [
            {"ts": 900 * index, "equity_usd": 10_000.0 + index} for index in range(equity_count)
        ],
        "intents": [
            {
                "intent_id": f"pool-1:entry:{index}:0",
                "stage": stage,
                "kind": "entry",
                "pool_id": "pool-1",
                "ts": 900 * index,
                "index": index,
            }
            for index in range(trade_count)
            for stage in ("proposed", "decided", "filled")
        ],
    }


def test_a_saved_run_reads_back_with_its_manifest_and_result(
    connection: sqlite3.Connection,
) -> None:
    # given
    store = RunStore(connection)
    manifest = make_manifest()

    # when
    store.save("run_abc", manifest, payload())
    stored = store.get("run_abc")

    # then
    assert stored is not None
    assert stored.status == "complete"
    assert stored.manifest == manifest
    assert stored.result["result_hash"] == "d" * 64
    assert len(stored.result["trades"]) == 1


def test_trades_and_equity_are_written_as_rows_in_order(
    connection: sqlite3.Connection,
) -> None:
    # given
    store = RunStore(connection)

    # when
    store.save("run_rows", make_manifest(), payload(trade_count=3, equity_count=4))

    # then
    trades = connection.execute(
        "SELECT seq, pool_id FROM trades WHERE run_id = ? ORDER BY seq", ("run_rows",)
    ).fetchall()
    equity = connection.execute(
        "SELECT ts, equity FROM equity_points WHERE run_id = ? ORDER BY ts", ("run_rows",)
    ).fetchall()
    assert [row["seq"] for row in trades] == [0, 1, 2]
    assert {row["pool_id"] for row in trades} == {"pool-1"}
    assert [row["equity"] for row in equity] == [10_000.0, 10_001.0, 10_002.0, 10_003.0]


def test_the_ledger_is_written_beside_the_trades(connection: sqlite3.Connection) -> None:
    # given
    store = RunStore(connection)

    # when
    store.save("run_ledger", make_manifest(), payload(trade_count=2))

    # then
    rows = connection.execute(
        "SELECT seq, intent_id, stage FROM intents WHERE run_id = ? ORDER BY seq",
        ("run_ledger",),
    ).fetchall()
    assert [row["stage"] for row in rows] == [
        "proposed",
        "decided",
        "filled",
        "proposed",
        "decided",
        "filled",
    ]
    assert {row["intent_id"] for row in rows} == {
        "pool-1:entry:0:0",
        "pool-1:entry:1:0",
    }


def test_a_duplicate_run_id_is_refused_and_leaves_no_partial_rows(
    connection: sqlite3.Connection,
) -> None:
    # given
    store = RunStore(connection)
    store.save("run_taken", make_manifest(), payload())

    # when / then
    with pytest.raises(RunExists):
        store.save("run_taken", make_manifest(), payload(trade_count=5))
    count = connection.execute(
        "SELECT COUNT(*) AS n FROM trades WHERE run_id = ?", ("run_taken",)
    ).fetchone()
    assert count is not None
    assert int(count["n"]) == 1


def test_an_unknown_run_is_none_rather_than_an_exception(
    connection: sqlite3.Connection,
) -> None:
    # given
    store = RunStore(connection)

    # when / then
    assert store.get("run_missing") is None


def test_recent_lists_newest_first(connection: sqlite3.Connection) -> None:
    # given
    store = RunStore(connection)
    store.save("run_old", make_manifest(started_at=1_700_000_000), payload())
    store.save(
        "run_new",
        make_manifest(started_at=1_700_009_000, result_hash="f" * 64),
        payload(tag="f"),
    )

    # when
    rows = store.recent(limit=5)

    # then
    assert [row[0] for row in rows] == ["run_new", "run_old"]
    assert rows[0][3] == "f" * 64


def test_the_stored_manifest_carries_the_inputs_needed_to_rerun(
    connection: sqlite3.Connection,
) -> None:
    # given
    store = RunStore(connection)
    manifest = make_manifest()
    store.save("run_manifest", manifest, payload())

    # when
    stored = store.get("run_manifest")

    # then
    assert stored is not None
    assert stored.manifest.strategy_hash == "a" * 64
    assert stored.manifest.candle_hashes == {"pool-1:15m": "c" * 64}
