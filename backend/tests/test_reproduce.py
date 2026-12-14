from __future__ import annotations

import json
import sqlite3
from dataclasses import replace
from typing import Any

import pytest

from helpers import make_manifest, simple_strategy, trending_bars
from strategy_lab.engine.loop import PoolSpec
from strategy_lab.engine.reproduce import first_divergence, reproduce_run
from strategy_lab.engine.runner import portfolio_run, single_pool_run
from strategy_lab.engine.runstore import RunStore
from strategy_lab.engine.splits import split_report
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import PoolMeta, Timeframe
from strategy_lab.risk.config import RiskConfig


def store_a_run(
    connection: sqlite3.Connection,
    cache: CandleCache,
    *,
    exit_above: float = 12.0,
    nonce: str = "nonce-1",
) -> tuple[RunStore, str]:
    bars = trending_bars()
    cache.upsert_pool(PoolMeta(pool_id="pool-1", network="solana", address="pool-1"))
    cache.upsert_candles("pool-1", Timeframe.M15, bars)
    store = RunStore(connection)
    outcome = single_pool_run(
        strategy=simple_strategy(exit_above=exit_above),
        pool_id="pool-1",
        candles=bars,
        store=store,
        code_state=("e" * 40, False),
        clock=lambda: 1_700_000_000,
        nonce=nonce,
    )
    return store, outcome.run_id


def test_versioned_rerun_preserves_inventory_and_prior_result(
    connection: sqlite3.Connection, cache: CandleCache
) -> None:
    # #given a strategy ending in inventory
    store, original_id = store_a_run(connection, cache, exit_above=1000)
    original = store.get(original_id)
    assert original and original.result["open_positions"]
    # #when rerun with identical inputs
    _, new_id = store_a_run(connection, cache, exit_above=1000, nonce="nonce-2")
    # #then
    assert original_id != new_id and store.get(original_id) == original
    assert original.manifest.validation["execution_model"] == "prior-bar/v1"
    assert original.manifest.validation["terminal_policy"] == "mark-last-close/v1"
    assert reproduce_run(new_id, store=store, cache=cache).ok


def test_a_run_reproduces_exactly_from_the_cache(
    connection: sqlite3.Connection, cache: CandleCache
) -> None:
    # given
    store, run_id = store_a_run(connection, cache)

    # when
    report = reproduce_run(run_id, store=store, cache=cache)

    # then
    assert report.ok is True
    assert report.stored_hash == report.recomputed_hash
    assert "Reproduced exactly" in report.message


def test_an_old_engine_run_is_not_recomputed_or_rewritten_under_new_fill_semantics(
    connection: sqlite3.Connection, cache: CandleCache
) -> None:
    # #given a persisted run explicitly identifying the earlier execution version
    store, run_id = store_a_run(connection, cache)
    stored = store.get(run_id)
    assert stored is not None
    legacy = stored.manifest.model_copy(update={"engine_version": "0.8.0"})
    connection.execute(
        "UPDATE runs SET manifest_json = ? WHERE id = ?", (legacy.stored_json(), run_id)
    )
    before = tuple(
        connection.execute(
            "SELECT manifest_json, result_json FROM runs WHERE id = ?", (run_id,)
        ).fetchone()
    )
    # #when
    report = reproduce_run(run_id, store=store, cache=cache)
    # #then
    after = tuple(
        connection.execute(
            "SELECT manifest_json, result_json FROM runs WHERE id = ?", (run_id,)
        ).fetchone()
    )
    assert (report.ok, report.recomputed_hash, "not supported" in report.message, after) == (
        False,
        None,
        True,
        before,
    )


def test_new_runs_identify_timestamp_split_reporting(
    connection: sqlite3.Connection, cache: CandleCache
) -> None:
    # #given a newly persisted synthetic run
    store, run_id = store_a_run(connection, cache)

    # #when its manifest is read back
    stored = store.get(run_id)
    assert stored is not None

    # #then derived reporting has a version without changing the execution engine
    assert stored.manifest.validation["split_report_version"] == 3


def test_a_staggered_portfolio_reproduces_corrected_split_counts(
    connection: sqlite3.Connection, cache: CandleCache
) -> None:
    # #given synthetic early and late histories with the same local exit index
    pools = [
        PoolSpec("early", tuple(trending_bars())),
        PoolSpec("late", tuple(replace(bar, ts=bar.ts + 27_000) for bar in trending_bars())),
    ]
    for pool in pools:
        cache.upsert_pool(PoolMeta(pool_id=pool.pool_id, network="solana", address=pool.pool_id))
        cache.upsert_candles(pool.pool_id, Timeframe.M15, pool.candles)
    store = RunStore(connection)
    outcome = portfolio_run(
        strategy=simple_strategy(), pools=pools, store=store, risk=RiskConfig(max_positions=5)
    )

    # #when the full stored run is reproduced
    report = reproduce_run(outcome.run_id, store=store, cache=cache)

    # #then reproduction agrees with timestamp-partitioned persisted trade counts
    assert (report.ok, [s["trade_count"] for s in outcome.payload["splits"]["segments"]]) == (
        True,
        [1, 1, 0],
    )


@pytest.mark.parametrize("report_version", [None, 2])
def test_wrong_split_tables_are_refused_without_rewriting_the_run(
    connection: sqlite3.Connection, cache: CandleCache, report_version: int | None
) -> None:
    # #given an old synthetic report with the original local-index attribution
    pools = [
        PoolSpec("early", tuple(trending_bars())),
        PoolSpec("late", tuple(replace(bar, ts=bar.ts + 27_000) for bar in trending_bars())),
    ]
    for pool in pools:
        cache.upsert_pool(PoolMeta(pool_id=pool.pool_id, network="solana", address=pool.pool_id))
        cache.upsert_candles(pool.pool_id, Timeframe.M15, pool.candles)
    store = RunStore(connection)
    outcome = portfolio_run(
        strategy=simple_strategy(), pools=pools, store=store, risk=RiskConfig(max_positions=5)
    )
    run_id = outcome.run_id
    stored = store.get(run_id)
    assert stored is not None
    validation = dict(stored.manifest.validation)
    if report_version is None:
        validation.pop("split_report_version")
    manifest = stored.manifest.model_copy(update={"validation": validation})
    payload = json.loads(json.dumps(stored.result))
    result = outcome.result
    # Recreate v1 membership by projecting local indices onto the shared timeline.
    payload["splits"] = split_report(
        replace(
            result,
            trades=tuple(replace(t, exit_ts=result.equity[t.exit_index].ts) for t in result.trades),
            decisions=tuple(replace(d, ts=result.equity[d.index].ts) for d in result.decisions),
        )
    )
    connection.execute(
        "UPDATE runs SET manifest_json = ?, result_json = ? WHERE id = ?",
        (manifest.stored_json(), json.dumps(payload), run_id),
    )
    before = tuple(
        connection.execute(
            "SELECT manifest_json, result_json FROM runs WHERE id = ?", (run_id,)
        ).fetchone()
    )

    # #when corrected reproduction checks the stored legacy report
    report = reproduce_run(run_id, store=store, cache=cache)

    # #then it refuses rather than silently repairing or accepting the old numbers
    after = tuple(
        connection.execute(
            "SELECT manifest_json, result_json FROM runs WHERE id = ?", (run_id,)
        ).fetchone()
    )
    assert (report.ok, "legacy split report" in report.message, after == before) == (
        False,
        report_version is None,
        True,
    )


@pytest.mark.parametrize("report_version", [None, 1])
def test_unchanged_legacy_single_pool_split_still_reproduces(
    connection: sqlite3.Connection, cache: CandleCache, report_version: int | None
) -> None:
    # #given a legacy report whose local and shared timeline agree
    store, run_id = store_a_run(connection, cache)
    stored = store.get(run_id)
    assert stored is not None
    validation = dict(stored.manifest.validation)
    if report_version is None:
        validation.pop("split_report_version")
    else:
        validation["split_report_version"] = report_version
    manifest = stored.manifest.model_copy(update={"validation": validation})
    connection.execute(
        "UPDATE runs SET manifest_json = ? WHERE id = ?", (manifest.stored_json(), run_id)
    )

    # #when the report is rechecked without any legacy bypass
    report = reproduce_run(run_id, store=store, cache=cache)

    # #then every table still agrees and the old row is readable
    assert report.ok is True


def test_unknown_split_report_version_is_refused_before_recomputation(
    connection: sqlite3.Connection, cache: CandleCache
) -> None:
    # #given a stored manifest claiming a future reporting implementation
    store, run_id = store_a_run(connection, cache)
    stored = store.get(run_id)
    assert stored is not None
    manifest = stored.manifest.model_copy(
        update={"validation": {**stored.manifest.validation, "split_report_version": 999}}
    )
    connection.execute(
        "UPDATE runs SET manifest_json = ? WHERE id = ?", (manifest.stored_json(), run_id)
    )

    # #when reproduction cannot interpret that version
    report = reproduce_run(run_id, store=store, cache=cache)

    # #then no new result is claimed
    assert (report.ok, report.recomputed_hash, "version is unsupported" in report.message) == (
        False,
        None,
        True,
    )


def test_changed_candles_are_refused_before_the_engine_runs(
    connection: sqlite3.Connection, cache: CandleCache
) -> None:
    # given: one cached close moves after the run was stored
    store, run_id = store_a_run(connection, cache)
    connection.execute(
        "UPDATE candles SET c = c + 1.0 WHERE pool_id = ? AND tf = ? AND ts = ?",
        ("pool-1", Timeframe.M15.value, 900),
    )

    # when
    report = reproduce_run(run_id, store=store, cache=cache)

    # then
    assert report.ok is False
    assert report.recomputed_hash is None
    assert "not the ones this run used" in report.message
    assert report.first_divergence is not None
    assert "candle hash" in report.first_divergence


def test_a_stored_result_that_disagrees_with_its_manifest_is_refused(
    connection: sqlite3.Connection, cache: CandleCache
) -> None:
    # given
    store, run_id = store_a_run(connection, cache)
    stored = store.get(run_id)
    assert stored is not None
    tampered = dict(stored.result)
    tampered["result_hash"] = "0" * 64
    connection.execute(
        "UPDATE runs SET result_json = ? WHERE id = ?",
        (json.dumps(tampered), run_id),
    )

    # when
    report = reproduce_run(run_id, store=store, cache=cache)

    # then
    assert report.ok is False
    assert report.recomputed_hash is None
    assert "changed after the run" in report.message


def test_a_portfolio_run_with_one_pool_replays_through_the_allocator(
    connection: sqlite3.Connection, cache: CandleCache
) -> None:
    # given: stored as a portfolio run, so replay must use that code path
    bars = trending_bars()
    cache.upsert_pool(PoolMeta(pool_id="pool-1", network="solana", address="pool-1"))
    cache.upsert_candles("pool-1", Timeframe.M15, bars)
    store = RunStore(connection)
    outcome = portfolio_run(
        strategy=simple_strategy(),
        pools=[PoolSpec(pool_id="pool-1", candles=tuple(bars), symbol="SOL")],
        store=store,
        code_state=("e" * 40, False),
        nonce="portfolio-1",
    )

    # when
    report = reproduce_run(outcome.run_id, store=store, cache=cache)

    # then
    assert report.ok is True, report.message
    assert report.recomputed_hash == report.stored_hash


def test_a_tampered_derived_table_is_caught_when_the_hash_still_matches(
    connection: sqlite3.Connection, cache: CandleCache
) -> None:
    # given: the segments claim trades the run did not make
    store, run_id = store_a_run(connection, cache)
    stored = store.get(run_id)
    assert stored is not None
    tampered = json.loads(json.dumps(stored.result))
    tampered["splits"]["segments"][0]["trade_count"] = 999
    connection.execute(
        "UPDATE runs SET result_json = ? WHERE id = ?",
        (json.dumps(tampered), run_id),
    )

    # when
    report = reproduce_run(run_id, store=store, cache=cache)

    # then
    assert report.ok is False
    assert report.recomputed_hash == report.stored_hash
    assert "derived tables" in report.message
    assert report.first_divergence is not None
    assert "splits" in report.first_divergence


def test_a_manifest_that_no_longer_describes_its_result_names_the_first_difference(
    connection: sqlite3.Connection, cache: CandleCache
) -> None:
    # given: the stored manifest claims a strategy that was never run
    store, run_id = store_a_run(connection, cache)
    stored = store.get(run_id)
    assert stored is not None
    other = simple_strategy(exit_above=11.5)
    swapped = stored.manifest.model_copy(
        update={"strategy": other.canonical(), "strategy_hash": other.strategy_hash()}
    )
    connection.execute(
        "UPDATE runs SET manifest_json = ? WHERE id = ?",
        (swapped.stored_json(), run_id),
    )

    # when
    report = reproduce_run(run_id, store=store, cache=cache)

    # then
    assert report.ok is False
    assert report.recomputed_hash is not None
    assert report.recomputed_hash != report.stored_hash
    assert report.first_divergence is not None
    assert report.first_divergence.startswith(("trades", "equity"))


def test_an_unknown_run_is_reported_rather_than_raising(
    connection: sqlite3.Connection, cache: CandleCache
) -> None:
    # given
    store = RunStore(connection)

    # when
    report = reproduce_run("run_missing", store=store, cache=cache)

    # then
    assert report.ok is False
    assert report.message == "No run with id run_missing"


def test_the_first_divergence_names_the_row_the_field_and_the_bar() -> None:
    # given
    stored: dict[str, Any] = {
        "trades": [{"entry_ts": 900, "exit_price": 11.88}],
        "equity": [],
    }
    fresh: dict[str, Any] = {
        "trades": [{"entry_ts": 900, "exit_price": 11.5}],
        "equity": [],
    }

    # when
    message = first_divergence(stored, fresh)

    # then
    assert message == "trades[0] at bar 900: exit_price 11.88 -> 11.5"


def test_a_manifest_built_by_hand_is_not_treated_as_reproducible(
    connection: sqlite3.Connection, cache: CandleCache
) -> None:
    # given: a manifest with no matching candles in the cache
    store = RunStore(connection)
    store.save("run_synthetic", make_manifest(), {"result_hash": "d" * 64})

    # when
    report = reproduce_run("run_synthetic", store=store, cache=cache)

    # then
    assert report.ok is False
    assert report.recomputed_hash is None
