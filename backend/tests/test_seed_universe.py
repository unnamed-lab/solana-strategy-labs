"""Synthetic provider responses only. No request may reach the real network."""

from __future__ import annotations

import asyncio
import sqlite3
import time
from dataclasses import replace
from functools import partial

import httpx
import pytest
from pydantic import SecretStr

from strategy_lab.config import Settings
from strategy_lab.engine.replaystore import ReplayStore
from strategy_lab.engine.reproduce import reproduce_run
from strategy_lab.engine.runner import single_pool_run
from strategy_lab.engine.runstore import RunStore
from strategy_lab.ingest import seed_universe
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient, CoinGeckoError
from strategy_lab.ingest.history import MarketHistory
from strategy_lab.ingest.models import Interval, PoolMeta, Timeframe
from strategy_lab.ingest.universes import UniverseCriteria, make_universe
from strategy_lab.store import connect

END = (int(time.time()) // 900 - 2) * 900
START = END - 60 * 900
NOW = END + 1_800
POOL = "1" * 32
QUIET_POOL = "2" * 32


def freeze(cache: CandleCache, pools: tuple[str, ...] = (POOL,)) -> str:
    for pool_id in pools:
        cache.upsert_pool(PoolMeta(pool_id=pool_id, network="solana", address=pool_id))
    universe = make_universe(UniverseCriteria(), pools, created_at=START)
    cache.save_universe(universe)
    return universe.id


def plan(cache: CandleCache, universe_id: str) -> tuple[seed_universe.PoolSeedPlan, ...]:
    return seed_universe.plan_universe(
        cache, universe_id, Timeframe.M15, start=START, end=END, now=NOW
    )


def argv(universe_id: str) -> list[str]:
    return ["--universe", universe_id, "--start", str(START), "--end", str(END)]


def test_plan_keeps_quiet_and_unseeded_frozen_members(cache: CandleCache) -> None:
    # given
    universe_id = freeze(cache, (QUIET_POOL, POOL))
    # when
    plans = plan(cache, universe_id)
    # then
    assert tuple(item.pool_id for item in plans) == (POOL, QUIET_POOL)


def test_covered_empty_history_needs_no_request(cache: CandleCache) -> None:
    # given
    universe_id = freeze(cache)
    cache.record_fetch(POOL, Timeframe.M15, Interval(START, END), rows=0)
    # when
    plans = plan(cache, universe_id)
    # then
    assert plans[0].page_ceiling == 0


def test_plan_subtracts_covered_middle_instead_of_refetching_it(cache: CandleCache) -> None:
    # given
    universe_id = freeze(cache)
    cache.record_fetch(POOL, Timeframe.M15, Interval(START + 900, END - 900), rows=0)
    # when
    plans = plan(cache, universe_id)
    # then
    assert plans[0].missing == (Interval(START, START + 900), Interval(END - 900, END))


@pytest.mark.parametrize("now", [END, END + 14, END + 15])
def test_plan_excludes_unsettled_bar_until_the_grace_boundary(cache: CandleCache, now: int) -> None:
    # given
    universe_id = freeze(cache)
    # when
    plans = seed_universe.plan_universe(
        cache, universe_id, Timeframe.M15, start=START, end=END, now=now
    )
    # then
    assert plans[0].missing[-1].end == (END if now == END + 15 else END - 900)


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (END, START),
        (START, START),
        (-900, END),
        (START + 1, END),
        (START, END - 1),
        (START, NOW + 900),
        (START - 181 * 86_400, END),
    ],
)
def test_invalid_ranges_refuse_before_any_import(cache: CandleCache, start: int, end: int) -> None:
    # given
    universe_id = freeze(cache)
    # when / then
    with pytest.raises(seed_universe.SeedPlanError):
        seed_universe.plan_universe(
            cache, universe_id, Timeframe.M15, start=start, end=end, now=NOW
        )


def test_unknown_universe_refuses_instead_of_using_latest(cache: CandleCache) -> None:
    # given
    freeze(cache)
    # when / then
    with pytest.raises(seed_universe.SeedPlanError, match="not found"):
        plan(cache, "missing")


def test_changed_membership_refuses_before_seeding(
    cache: CandleCache, connection: sqlite3.Connection
) -> None:
    # given
    universe_id = freeze(cache)
    connection.execute("UPDATE universes SET universe_hash = ?", ("changed",))
    # when / then
    with pytest.raises(seed_universe.SeedPlanError, match="integrity"):
        plan(cache, universe_id)


def test_non_pool_identifier_refuses_instead_of_becoming_an_outbound_path(
    cache: CandleCache,
) -> None:
    # given
    universe_id = freeze(cache, ("../outside",))
    # when / then
    with pytest.raises(seed_universe.SeedPlanError, match="Solana pool metadata"):
        plan(cache, universe_id)


def test_dry_run_performs_no_writes_or_import(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # given
    connection = connect(settings.db_file)
    universe_id = freeze(CandleCache(connection))
    before = connection.total_changes
    monkeypatch.setattr(seed_universe, "get_settings", lambda: settings)
    monkeypatch.setattr(seed_universe, "_now", lambda: NOW)
    # when
    try:
        status = seed_universe.main(argv(universe_id))
        # then
        assert (status, "Dry run" in capsys.readouterr().out, connection.total_changes) == (
            0,
            True,
            before,
        )
    finally:
        connection.close()


def test_dry_run_does_not_create_missing_database(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    monkeypatch.setattr(seed_universe, "get_settings", lambda: settings)
    # when
    status = seed_universe.main(argv("unknown"))
    # then
    assert (status, settings.db_file.exists()) == (2, False)


def test_large_attempt_ceiling_requires_second_confirmation(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    connection = connect(settings.db_file)
    universe_id = freeze(CandleCache(connection))
    connection.close()
    monkeypatch.setattr(seed_universe, "get_settings", lambda: settings)
    monkeypatch.setattr(seed_universe, "_now", lambda: NOW)
    monkeypatch.setattr(seed_universe, "CONFIRM_THRESHOLD", 1)
    # when
    status = seed_universe.main([*argv(universe_id), "--yes"])
    # then
    assert status == 2


def test_fully_cached_execution_does_not_require_a_key(settings: Settings) -> None:
    # given
    settings = settings.model_copy(update={"coingecko_api_key": SecretStr("")})
    plans = (seed_universe.PoolSeedPlan(POOL, (), ()),)
    # when
    status = asyncio.run(seed_universe.seed_plans(plans, Timeframe.M15, settings=settings))
    # then
    assert status == 0


def provider_fixture(request: httpx.Request) -> httpx.Response:
    if QUIET_POOL in request.url.path:
        rows: list[list[float]] = []
    else:
        rows = [
            [START + index * 900, 10 + index / 10, 11 + index / 10, 9, 10 + index / 10, 10000]
            for index in reversed(range(60))
        ]
    return httpx.Response(200, json={"data": {"attributes": {"ohlcv_list": rows}}})


def test_seeded_universe_drives_chart_engine_reproduce_and_recorded_replay(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    from helpers import simple_strategy

    # given: synthetic response enters through the real ingestion boundary
    connection = connect(settings.db_file)
    cache = CandleCache(connection)
    universe_id = freeze(cache, (POOL, QUIET_POOL))
    plans = plan(cache, universe_id)
    monkeypatch.setattr(
        seed_universe,
        "CoinGeckoClient",
        partial(
            CoinGeckoClient,
            transport=httpx.MockTransport(provider_fixture),
            clock=lambda: NOW,
        ),
    )
    try:
        # when
        status = asyncio.run(seed_universe.seed_plans(plans, Timeframe.M15, settings=settings))
        chart = MarketHistory(connection).page(POOL, "15m", now=NOW)
        bars = cache.read_candles(POOL, Timeframe.M15)
        store = RunStore(connection)
        run = single_pool_run(
            strategy=simple_strategy(),
            pool_id=POOL,
            candles=bars,
            store=store,
            data_origin="synthetic",
        )
        connection.execute("BEGIN")
        try:
            replay_store = ReplayStore(connection)
            replay = replay_store.descriptor(run.run_id)
            frames = []
            for chunk in replay["chunks"]:
                frames.extend(
                    replay_store.frames(
                        run.run_id,
                        artifact_hash=replay["artifact_hash"],
                        start=chunk["start_frame"],
                    )["frames"]
                )
        finally:
            connection.execute("ROLLBACK")
        universe = cache.get_universe(universe_id)
        assert universe is not None
        # then: one snapshot, no second chart or replay engine
        assert (
            status,
            chart.candles == tuple(bars),
            reproduce_run(run.run_id, store=store, cache=cache).ok,
            replay["status"],
            universe.pool_ids,
            len(frames),
        ) == (0, True, True, "ready", (POOL, QUIET_POOL), len(bars))
    finally:
        connection.close()


def test_repeating_seed_plans_uses_coverage_without_constructing_client(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    connection = connect(settings.db_file)
    cache = CandleCache(connection)
    universe_id = freeze(cache)
    cache.record_fetch(POOL, Timeframe.M15, Interval(START, END), rows=0)
    plans = plan(cache, universe_id)
    # when
    try:
        status = asyncio.run(seed_universe.seed_plans(plans, Timeframe.M15, settings=settings))
        # then
        assert (status, connection.execute("SELECT COUNT(*) FROM api_ledger").fetchone()[0]) == (
            0,
            0,
        )
    finally:
        connection.close()


def test_partial_coverage_is_not_reported_as_complete(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    connection = connect(settings.db_file)
    universe_id = freeze(CandleCache(connection))
    plans = tuple(
        replace(item, page_limits=(1,)) for item in plan(CandleCache(connection), universe_id)
    )
    connection.close()
    monkeypatch.setattr(
        seed_universe,
        "CoinGeckoClient",
        partial(
            CoinGeckoClient,
            transport=httpx.MockTransport(
                lambda request: httpx.Response(
                    200,
                    json={"data": {"attributes": {"ohlcv_list": [[END - 900, 1, 1, 1, 1, 1]]}}},
                )
            ),
            clock=lambda: NOW,
        ),
    )
    # when
    status = asyncio.run(seed_universe.seed_plans(plans, Timeframe.M15, settings=settings))
    # then
    assert status == 1


def test_auth_failure_is_sanitised_and_preserves_membership(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # given
    connection = connect(settings.db_file)
    cache = CandleCache(connection)
    universe_id = freeze(cache)
    plans = plan(cache, universe_id)
    before = cache.row_count(POOL, Timeframe.M15)
    connection.close()
    monkeypatch.setattr(
        seed_universe,
        "CoinGeckoClient",
        partial(
            CoinGeckoClient,
            transport=httpx.MockTransport(
                lambda request: httpx.Response(401, json={"message": "untrusted-provider-body"})
            ),
        ),
    )
    # when / then
    with pytest.raises(CoinGeckoError) as caught:
        asyncio.run(seed_universe.seed_plans(plans, Timeframe.M15, settings=settings))
    assert "untrusted-provider-body" not in str(caught.value)
    verify = connect(settings.db_file, read_only=True)
    try:
        assert CandleCache(verify).row_count(POOL, Timeframe.M15) == before
        assert CandleCache(verify).get_universe(universe_id) is not None
    finally:
        verify.close()
