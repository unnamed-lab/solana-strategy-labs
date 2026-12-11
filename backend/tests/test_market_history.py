"""Cache-only market reads against labelled synthetic temporary data."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient

from strategy_lab.api.deps import settings_dep
from strategy_lab.api.errors import ApiError, api_error_handler, validation_error_handler
from strategy_lab.api.reference import router
from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.history import HistoryScanLimit, MarketHistory
from strategy_lab.ingest.models import Candle, CandleFlag, PoolMeta
from strategy_lab.resample import resample
from strategy_lab.timeframes import Timeframe

POOL = "synthetic-pool"
NOW = 1_800_000_000


@pytest.fixture
def market_client(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    def deny_provider_client(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("Public market reads must not instantiate a provider client")

    monkeypatch.setattr("strategy_lab.ingest.client.CoinGeckoClient.__init__", deny_provider_client)
    app = FastAPI()
    app.include_router(router)
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.dependency_overrides[settings_dep] = lambda: settings
    monkeypatch.setattr("strategy_lab.api.reference.time.time", lambda: float(NOW))
    with TestClient(app) as client:
        yield client


def synthetic_bars(count: int, *, start: int = 0, step: int = 900) -> list[Candle]:
    return [
        Candle(start + i * step, 10.0 + i, 12.0 + i, 9.0 + i, 11.0 + i, float(i + 1))
        for i in range(count)
    ]


def test_native_page_keeps_latest_rows_in_ascending_order(
    cache: CandleCache, connection: sqlite3.Connection
) -> None:
    # given
    cache.upsert_candles(POOL, Timeframe.M15, synthetic_bars(10))
    # when
    page = MarketHistory(connection).page(POOL, "15m", limit=3, now=NOW)
    # then
    assert [bar.ts for bar in page.candles] == [6_300, 7_200, 8_100]


def test_native_paging_has_no_duplicate_or_omitted_bar(
    cache: CandleCache, connection: sqlite3.Connection
) -> None:
    # given
    bars = synthetic_bars(10)
    cache.upsert_candles(POOL, Timeframe.M15, bars)
    history = MarketHistory(connection)
    pages: list[Candle] = []
    end = None
    # when
    while True:
        page = history.page(POOL, "15m", limit=3, now=NOW, end=end)
        pages = [*page.candles, *pages]
        if not page.has_more:
            break
        end = page.oldest_ts
    # then
    assert pages == bars


def test_native_query_uses_limit_instead_of_reading_the_entire_cache(
    cache: CandleCache, connection: sqlite3.Connection
) -> None:
    # given
    cache.upsert_candles(POOL, Timeframe.M15, synthetic_bars(100))
    statements: list[str] = []
    connection.set_trace_callback(statements.append)
    # when
    MarketHistory(connection).page(POOL, "15m", limit=2, now=NOW)
    # then
    assert any("ORDER BY ts DESC LIMIT 3" in query for query in statements)


def test_native_query_uses_the_existing_primary_key(connection: sqlite3.Connection) -> None:
    # given
    # when
    plan = connection.execute(
        "EXPLAIN QUERY PLAN SELECT ts, o, h, l, c, v, flags FROM candles "
        "WHERE pool_id = ? AND tf = ? AND ts >= ? AND ts < ? ORDER BY ts DESC LIMIT ?",
        (POOL, "15m", 0, NOW, 3),
    ).fetchall()
    # then
    assert any("SEARCH candles USING PRIMARY KEY" in str(row["detail"]) for row in plan)


def test_half_open_native_bounds_preserve_timestamp_semantics(
    cache: CandleCache, connection: sqlite3.Connection
) -> None:
    # given
    cache.upsert_candles(POOL, Timeframe.M15, synthetic_bars(6))
    # when
    page = MarketHistory(connection).page(POOL, "15m", start=900, end=2_700, now=NOW)
    # then
    assert [bar.ts for bar in page.candles] == [900, 1_800]


@pytest.mark.parametrize("now,expected", [(1_814, [0]), (1_815, [0, 900])])
def test_native_candles_need_the_full_close_grace(
    cache: CandleCache, connection: sqlite3.Connection, now: int, expected: list[int]
) -> None:
    # given
    cache.upsert_candles(POOL, Timeframe.M15, synthetic_bars(3))
    # when
    page = MarketHistory(connection).page(POOL, "15m", now=now)
    # then
    assert [bar.ts for bar in page.candles] == expected


def test_chart_thirty_minutes_combines_ohlcv_and_flags(
    cache: CandleCache, connection: sqlite3.Connection
) -> None:
    # given
    bars = [Candle(0, 10, 13, 8, 12, 3, 2), Candle(900, 12, 15, 9, 11, 4, 8)]
    cache.upsert_candles(POOL, Timeframe.M15, bars)
    # when
    page = MarketHistory(connection).page(POOL, "30m", now=NOW)
    # then
    assert page.candles == (Candle(0, 10, 15, 8, 11, 7, 10),)


def test_thirty_minutes_drops_gapped_and_partial_edge_buckets(
    cache: CandleCache, connection: sqlite3.Connection
) -> None:
    # given
    bars = synthetic_bars(9)
    cache.upsert_candles(POOL, Timeframe.M15, [bars[i] for i in [1, 2, 3, 4, 6, 7, 8]])
    # when
    page = MarketHistory(connection).page(POOL, "30m", now=NOW)
    # then
    assert [bar.ts for bar in page.candles] == [1_800, 5_400]


def test_thirty_minutes_does_not_publish_a_forming_target_bucket(
    cache: CandleCache, connection: sqlite3.Connection
) -> None:
    # given
    cache.upsert_candles(POOL, Timeframe.M15, synthetic_bars(4))
    # when
    page = MarketHistory(connection).page(POOL, "30m", now=3_614)
    # then
    assert [bar.ts for bar in page.candles] == [0]


def test_coarser_read_matches_the_shared_engine_resampler(
    cache: CandleCache, connection: sqlite3.Connection
) -> None:
    # given
    bars = synthetic_bars(12)
    cache.upsert_candles(POOL, Timeframe.M15, bars)
    # when
    page = MarketHistory(connection).page(POOL, "1h", now=NOW)
    # then
    assert page.candles == resample(bars, Timeframe.M15, Timeframe.H1).candles


@pytest.mark.parametrize(
    "source,target,count",
    [
        (Timeframe.M1, Timeframe.M5, 15),
        (Timeframe.M5, Timeframe.M15, 9),
        (Timeframe.M15, Timeframe.H4, 32),
        (Timeframe.M15, Timeframe.H12, 96),
        (Timeframe.M15, Timeframe.D1, 192),
    ],
)
def test_all_coarser_frames_reuse_the_engine_aggregate(
    cache: CandleCache,
    connection: sqlite3.Connection,
    source: Timeframe,
    target: Timeframe,
    count: int,
) -> None:
    # given
    bars = synthetic_bars(count, step=source.seconds)
    cache.upsert_candles(POOL, source, bars)
    # when
    page = MarketHistory(connection).page(POOL, target.value, now=NOW)
    # then
    assert page.candles == resample(bars, source, target).candles


def test_native_target_is_preferred_when_present(
    cache: CandleCache, connection: sqlite3.Connection
) -> None:
    # given
    native = synthetic_bars(2, step=3_600)
    cache.upsert_candles(POOL, Timeframe.H1, native)
    cache.upsert_candles(POOL, Timeframe.M15, synthetic_bars(12))
    # when
    page = MarketHistory(connection).page(POOL, "1h", now=NOW)
    # then
    assert (page.candles, page.source_timeframe, page.derived) == (tuple(native), "1h", False)


def test_finest_suitable_cached_source_is_selected(
    cache: CandleCache, connection: sqlite3.Connection
) -> None:
    # given
    cache.upsert_candles(POOL, Timeframe.M1, synthetic_bars(60, step=60))
    cache.upsert_candles(POOL, Timeframe.M15, synthetic_bars(4))
    # when
    page = MarketHistory(connection).page(POOL, "1h", now=NOW)
    # then
    assert (page.source_timeframe, page.derived) == ("1m", True)


def test_finer_data_is_never_invented_from_a_coarser_cache(
    cache: CandleCache, connection: sqlite3.Connection
) -> None:
    # given
    cache.upsert_candles(POOL, Timeframe.H1, synthetic_bars(3, step=3_600))
    # when
    page = MarketHistory(connection).page(POOL, "5m", now=NOW)
    # then
    assert page.candles == ()


def test_empty_source_stays_unavailable(connection: sqlite3.Connection) -> None:
    # given
    # when
    page = MarketHistory(connection).page(POOL, "1d", now=NOW)
    # then
    assert (page.candles, page.has_more, page.source_timeframe) == ((), False, None)


def test_derived_paging_looks_past_gaps_without_repeating_bars(
    cache: CandleCache, connection: sqlite3.Connection
) -> None:
    # given
    bars = synthetic_bars(20)
    cache.upsert_candles(POOL, Timeframe.M15, [bar for i, bar in enumerate(bars) if i != 13])
    history = MarketHistory(connection)
    latest = history.page(POOL, "30m", limit=2, now=NOW)
    # when
    previous = history.page(POOL, "30m", limit=2, now=NOW, end=latest.oldest_ts)
    # then
    assert [bar.ts for bar in (*previous.candles, *latest.candles)] == [
        9_000,
        12_600,
        14_400,
        16_200,
    ]


def test_derived_bounds_select_whole_buckets_by_their_open_timestamp(
    cache: CandleCache, connection: sqlite3.Connection
) -> None:
    # given
    cache.upsert_candles(POOL, Timeframe.M15, synthetic_bars(8))
    # when
    page = MarketHistory(connection).page(POOL, "30m", start=901, end=3_601, now=NOW)
    # then
    assert [bar.ts for bar in page.candles] == [1_800, 3_600]


def test_misaligned_source_cannot_manufacture_a_complete_bucket(
    cache: CandleCache, connection: sqlite3.Connection
) -> None:
    # given
    cache.upsert_candles(POOL, Timeframe.M15, synthetic_bars(2, start=1))
    # when
    page = MarketHistory(connection).page(POOL, "30m", now=NOW)
    # then
    assert page.candles == ()


def test_source_scan_budget_refuses_instead_of_claiming_history_ended(
    cache: CandleCache, connection: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    monkeypatch.setattr("strategy_lab.ingest.history.MAX_SOURCE_ROWS", 4)
    cache.upsert_candles(POOL, Timeframe.M15, synthetic_bars(20))
    # when / then
    with pytest.raises(HistoryScanLimit, match="source-row budget"):
        MarketHistory(connection).page(POOL, "1h", now=NOW)


@pytest.mark.parametrize(
    "query",
    [
        "limit=0",
        "limit=5001",
        "start=-1",
        "end=999999999999999999999",
        "start=900&end=0",
        "start=900&end=900",
        "timeframe=2m",
    ],
)
def test_bad_history_bounds_are_validation_errors(
    market_client: TestClient, connection: sqlite3.Connection, query: str
) -> None:
    # given
    # when
    response = market_client.get(f"/api/pools/{POOL}/candles?{query}")
    # then
    assert (response.status_code, response.json()["error"]["code"]) == (422, "validation_error")


def test_default_candle_envelope_is_backwards_compatible(
    market_client: TestClient, cache: CandleCache
) -> None:
    # given
    cache.upsert_candles(POOL, Timeframe.M15, synthetic_bars(4))
    # when
    body = market_client.get(f"/api/pools/{POOL}/candles").json()
    # then
    assert set(body) == {"provenance", "pool_id", "timeframe", "candles"}


def test_chart_metadata_reports_derived_source_and_exclusive_cursor(
    market_client: TestClient, cache: CandleCache
) -> None:
    # given
    cache.upsert_candles(POOL, Timeframe.M15, synthetic_bars(8))
    # when
    body = market_client.get(
        f"/api/pools/solana_{POOL}/candles?timeframe=30m&limit=2&include_metadata=true"
    ).json()
    # then
    assert {
        key: body[key]
        for key in [
            "pool_id",
            "source_timeframe",
            "derived",
            "has_more",
            "oldest_ts",
            "next_end",
            "currency",
            "provider",
        ]
    } == {
        "pool_id": POOL,
        "source_timeframe": "15m",
        "derived": True,
        "has_more": True,
        "oldest_ts": 3_600,
        "next_end": 3_600,
        "currency": "usd",
        "provider": "unknown",
    }


def test_unavailable_history_uses_the_existing_no_data_error(
    market_client: TestClient, connection: sqlite3.Connection
) -> None:
    # given
    # when
    response = market_client.get(f"/api/pools/{POOL}/candles?timeframe=30m")
    # then
    assert (response.status_code, response.json()["error"]["code"]) == (404, "no_data")


def test_scan_limit_is_an_actionable_api_refusal(
    market_client: TestClient, cache: CandleCache, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    monkeypatch.setattr("strategy_lab.ingest.history.MAX_SOURCE_ROWS", 4)
    cache.upsert_candles(POOL, Timeframe.M15, synthetic_bars(20))
    # when
    response = market_client.get(f"/api/pools/{POOL}/candles?timeframe=1h")
    # then
    assert (response.status_code, response.json()["error"]["code"]) == (422, "history_scan_limit")


def test_end_of_history_metadata_does_not_offer_another_cursor(
    market_client: TestClient, cache: CandleCache
) -> None:
    # given
    cache.upsert_candles(POOL, Timeframe.M15, synthetic_bars(2))
    # when
    body = market_client.get(f"/api/pools/{POOL}/candles?include_metadata=true").json()
    # then
    assert (body["has_more"], body["next_end"], body["oldest_ts"]) == (False, None, 0)


def test_public_history_reads_do_not_write_or_spend_quota(
    market_client: TestClient, cache: CandleCache, connection: sqlite3.Connection
) -> None:
    # given
    cache.upsert_candles(POOL, Timeframe.M15, synthetic_bars(8))
    before = connection.total_changes
    # when
    market_client.get(f"/api/pools/{POOL}/candles?timeframe=30m")
    # then
    assert (
        connection.total_changes,
        connection.execute("SELECT COUNT(*) FROM api_ledger").fetchone()[0],
    ) == (before, 0)


def seed_catalogue(cache: CandleCache) -> None:
    for pool_id, name, dex in [
        ("a", "Synthetic Cat / USD", "raydium"),
        ("b", "Synthetic Dog / USD", "orca"),
        ("c", "Synthetic Cat / SOL", "orca"),
    ]:
        cache.upsert_pool(
            PoolMeta(
                pool_id,
                "solana",
                pool_id,
                name=name,
                dex=dex,
                base_token=f"token-{pool_id}",
                base_symbol=pool_id.upper(),
            )
        )
    cache.upsert_candles("a", Timeframe.M15, synthetic_bars(1))
    cache.upsert_candles("b", Timeframe.M15, synthetic_bars(1, start=NOW - NOW % 900 - 1_800))


def test_pool_search_filters_before_paging(market_client: TestClient, cache: CandleCache) -> None:
    # given
    seed_catalogue(cache)
    # when
    body = market_client.get("/api/pools?q=cat&limit=1&offset=1&include_metadata=true").json()
    # then
    assert ([row["pool_id"] for row in body["pools"]], body["total"], body["has_more"]) == (
        ["c"],
        2,
        False,
    )


def test_ranked_pools_prefer_non_stable_bases_then_volume_liquidity_and_id(
    market_client: TestClient,
    cache: CandleCache,
) -> None:
    # given
    for pool_id, symbol, volume, liquidity in [
        ("stable", "usdc", 1_000_000.0, 1_000_000.0),
        ("b", "SOL", 100.0, 500.0),
        ("a", "SOL", 100.0, 500.0),
        ("liquid", "CAT", 100.0, 900.0),
        ("volume", "DOG", 200.0, 1.0),
        ("missing", "DOG", None, None),
    ]:
        cache.upsert_pool(
            PoolMeta(
                pool_id,
                "solana",
                pool_id,
                base_symbol=symbol,
                quote_symbol="USDC",
                volume_h24_usd=volume,
                reserve_usd=liquidity,
            )
        )
    # when
    body = market_client.get("/api/pools?ranked=true").json()
    # then
    assert [row["pool_id"] for row in body["pools"]] == [
        "volume",
        "liquid",
        "a",
        "b",
        "missing",
        "stable",
    ]


def test_ranked_order_is_applied_before_pagination(
    market_client: TestClient,
    cache: CandleCache,
) -> None:
    # given
    for pool_id, volume in [("a", 1.0), ("b", 2.0), ("c", 3.0)]:
        cache.upsert_pool(
            PoolMeta(
                pool_id,
                "solana",
                pool_id,
                base_symbol="SOL",
                volume_h24_usd=volume,
            )
        )
    # when
    body = market_client.get("/api/pools?ranked=true&limit=1&offset=1").json()
    # then
    assert [row["pool_id"] for row in body["pools"]] == ["b"]


def test_ranking_is_opt_in_and_does_not_change_legacy_catalogue_order(
    market_client: TestClient,
    cache: CandleCache,
) -> None:
    # given
    for pool_id, volume in [("b", 20.0), ("a", 1.0)]:
        cache.upsert_pool(
            PoolMeta(
                pool_id,
                "solana",
                pool_id,
                base_symbol="SOL",
                volume_h24_usd=volume,
            )
        )
    # when
    body = market_client.get("/api/pools").json()
    # then
    assert [row["pool_id"] for row in body["pools"]] == ["a", "b"]


@pytest.mark.parametrize(
    "query,expected",
    [
        ("dex=ORCA&status=alive", ["b"]),
        ("status=dead", ["a"]),
        ("status=unknown", ["c"]),
        ("q=token-b", ["b"]),
        ("q=ORCA", ["b", "c"]),
        ("q=solana_c", ["c"]),
        ("q=%25", []),
    ],
)
def test_pool_filters_are_literal_and_keep_activity_semantics(
    market_client: TestClient, cache: CandleCache, query: str, expected: list[str]
) -> None:
    # given
    seed_catalogue(cache)
    # when
    body = market_client.get(f"/api/pools?{query}").json()
    # then
    assert [row["pool_id"] for row in body["pools"]] == expected


def test_pool_detail_matches_the_list_contract(
    market_client: TestClient, cache: CandleCache
) -> None:
    # given
    seed_catalogue(cache)
    listed = market_client.get("/api/pools?q=solana_a").json()
    # when
    detail = market_client.get("/api/pools/solana_a").json()
    # then
    assert detail == listed


def test_offset_beyond_filtered_pools_is_an_empty_page_with_the_total(
    market_client: TestClient, cache: CandleCache
) -> None:
    # given
    seed_catalogue(cache)
    # when
    body = market_client.get("/api/pools?q=cat&offset=10&include_metadata=true").json()
    # then
    assert (body["pools"], body["total"], body["has_more"]) == ([], 2, False)


def test_unknown_pool_detail_is_a_404(
    market_client: TestClient, connection: sqlite3.Connection
) -> None:
    # given
    # when
    response = market_client.get("/api/pools/absent")
    # then
    assert (response.status_code, response.json()["error"]["code"]) == (404, "not_found")


@pytest.mark.parametrize("query", ["limit=501", "offset=-1", "status=inactive"])
def test_pool_page_bounds_are_validated(
    market_client: TestClient, connection: sqlite3.Connection, query: str
) -> None:
    # given
    # when
    response = market_client.get(f"/api/pools?{query}")
    # then
    assert response.status_code == 422


def test_source_quality_flags_are_kept(cache: CandleCache, connection: sqlite3.Connection) -> None:
    # given
    bars = [
        Candle(0, 10, 12, 9, 11, 0, int(CandleFlag.ZERO_VOLUME)),
        Candle(900, 11, 12, 9, 10, 1, int(CandleFlag.GAP_BEFORE)),
    ]
    cache.upsert_candles(POOL, Timeframe.M15, bars)
    # when
    page = MarketHistory(connection).page(POOL, "30m", now=NOW)
    # then
    assert page.candles[0].flags == int(CandleFlag.ZERO_VOLUME | CandleFlag.GAP_BEFORE)
