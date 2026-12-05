from __future__ import annotations

import json
import sqlite3
from typing import Any

from helpers import make_manifest, simple_strategy, trending_bars
from strategy_lab.engine.loop import PoolSpec
from strategy_lab.engine.reproduce import first_divergence, reproduce_run
from strategy_lab.engine.runner import portfolio_run, single_pool_run
from strategy_lab.engine.runstore import RunStore
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import PoolMeta, Timeframe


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
