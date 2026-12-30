"""Offline synthetic contracts for the coin-only archive."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from strategy_lab.markets.models import MarketAsset
from strategy_lab.markets.store import MarketStore
from strategy_lab.markets.store import initialise as initialise_markets
from strategy_lab.modellab.coin_archive import (
    archive_plan,
    fetch_archive,
    freeze_top_fifty,
    initialise_archive,
    lock_top_fifty,
    main,
)


@pytest.fixture
def archive_store() -> MarketStore:
    # given
    connection = sqlite3.connect(":memory:")
    initialise_markets(connection)
    initialise_archive(connection)
    store = MarketStore(connection)
    store.save_assets(
        [
            MarketAsset(
                id=f"coingecko:crypto:{coin_id}",
                provider_asset_id=coin_id,
                symbol=symbol,
                name=symbol,
                kind="crypto",
                currency="USD",
                rank=rank,
                provider="coingecko",
                updated_at=100_000,
            )
            for rank, (coin_id, symbol) in enumerate(
                [
                    ("bitcoin", "BTC"),
                    ("ethereum", "ETH"),
                    ("tether", "USDT"),
                    ("ripple", "XRP"),
                    ("solana", "SOL"),
                ]
                + [(f"coin-{n}", f"C{n}") for n in range(6, 51)],
                start=1,
            )
        ]
    )
    yield store
    connection.close()


def test_snapshot_freezes_canonical_ids_and_prioritises_requested_anchors(
    archive_store: MarketStore,
) -> None:
    # when
    assets = freeze_top_fifty(archive_store)
    # then
    assert [a.provider_asset_id for a in assets[:4]] == ["bitcoin", "ethereum", "solana", "ripple"]


def test_snapshot_refuses_mixed_catalogue_dates(archive_store: MarketStore) -> None:
    # given
    archive_store.connection.execute(
        "UPDATE market_assets SET updated_at = ? WHERE rank = ?", (100_001, 50)
    )
    # when / then
    with pytest.raises(ValueError, match="same catalogue snapshot"):
        freeze_top_fifty(archive_store)


def test_locked_snapshot_retains_original_ids_after_catalogue_refresh(
    archive_store: MarketStore,
) -> None:
    # given
    original = lock_top_fifty(archive_store)
    archive_store.connection.execute("DELETE FROM market_assets WHERE rank=?", (50,))
    # when
    restored = freeze_top_fifty(archive_store)
    # then
    assert [asset.provider_asset_id for asset in restored] == [
        asset.provider_asset_id for asset in original
    ]


def test_plan_is_breadth_first_and_coin_only(archive_store: MarketStore) -> None:
    # when
    plan = archive_plan(
        archive_store,
        freeze_top_fifty(archive_store)[:2],
        timeframe="1h",
        start=3_600,
        end=65 * 86_400,
        now=70 * 86_400,
    )
    # then
    assert [(item.coin_id, item.start) for item in plan[:4]] == [
        ("bitcoin", 3_600),
        ("ethereum", 3_600),
        ("bitcoin", 3_600 + 31 * 86_400),
        ("ethereum", 3_600 + 31 * 86_400),
    ]


def test_read_only_existing_store_can_plan_before_archive_schema_exists(
    archive_store: MarketStore,
) -> None:
    # given
    archive_store.connection.execute("DROP TABLE coin_archive_chunks")
    # when
    plan = archive_plan(
        archive_store,
        freeze_top_fifty(archive_store)[:1],
        timeframe="1d",
        start=86_400,
        end=172_800,
        now=300_000,
    )
    # then
    assert len(plan) == 1


def test_shifted_window_does_not_refetch_checkpointed_sparse_history(
    archive_store: MarketStore,
) -> None:
    # given
    asset = freeze_top_fifty(archive_store)[0]
    start = 86_400
    boundary = start + 180 * 86_400
    archive_store.connection.execute(
        "INSERT INTO coin_archive_chunks VALUES (?,?,?,?,?,?)",
        (asset.id, "1d", start, boundary, boundary + 100, 0),
    )
    # when
    plan = archive_plan(
        archive_store,
        [asset],
        timeframe="1d",
        start=start + 86_400,
        end=boundary + 86_400,
        now=boundary + 200_000,
    )
    # then
    assert [(item.start, item.end) for item in plan] == [(boundary, boundary + 86_400)]


def test_offgrid_existing_bar_cannot_complete_chunk(archive_store: MarketStore) -> None:
    # given
    asset = freeze_top_fifty(archive_store)[0]
    archive_store.connection.execute(
        "INSERT INTO market_candles VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (asset.id, "1d", 86_401, 1, 1, 1, 1, None, "coingecko", 300_000, "unavailable"),
    )
    # when
    plan = archive_plan(
        archive_store, [asset], timeframe="1d", start=86_400, end=172_800, now=300_000
    )
    # then
    assert len(plan) == 1


def test_offline_cli_reports_ranked_ids_and_pending_calls(
    archive_store: MarketStore, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # given
    db = tmp_path / "archive.sqlite"
    with sqlite3.connect(db) as target:
        archive_store.connection.backup(target)
    # when
    code = main(
        ["--database", str(db), "--start", "1970-01-02", "--end", "1970-01-03", "--now", "300000"]
    )
    result = json.loads(capsys.readouterr().out)
    # then
    assert (code, result["assets"][0]["id"], result["pendingDailyCalls"]) == (0, "bitcoin", 50)


@pytest.mark.asyncio
async def test_successful_chunk_is_checkpointed_and_resumed_without_calls(
    archive_store: MarketStore,
) -> None:
    # given
    asset = freeze_top_fifty(archive_store)[0]

    class FakeClient:
        calls = 0

        async def fetch_coin_ohlc(
            self, coin_id: str, timeframe: str, *, start: int, end: int
        ) -> list[list[float]]:
            self.calls += 1
            assert (coin_id, timeframe) == ("bitcoin", "1h")
            return [[float(start), 10, 12, 9, 11]]

    lock_top_fifty(archive_store)
    client = FakeClient()
    plan = archive_plan(archive_store, [asset], timeframe="1h", start=3_600, end=7_200, now=12_000)
    # when
    result = await fetch_archive(client, archive_store, plan, now=12_000, max_calls=1)
    resumed = archive_plan(
        archive_store, [asset], timeframe="1h", start=3_600, end=7_200, now=12_000
    )
    # then
    assert (result, client.calls, len(resumed)) == ((1, 1), 1, 0)


@pytest.mark.asyncio
async def test_reusing_plan_does_not_issue_a_second_request(archive_store: MarketStore) -> None:
    # given
    lock_top_fifty(archive_store)
    asset = freeze_top_fifty(archive_store)[0]

    class FakeClient:
        calls = 0

        async def fetch_coin_ohlc(
            self, coin_id: str, timeframe: str, *, start: int, end: int
        ) -> list[list[float]]:
            self.calls += 1
            return []

    plan = archive_plan(
        archive_store, [asset], timeframe="1d", start=86_400, end=172_800, now=300_000
    )
    client = FakeClient()
    # when
    await fetch_archive(client, archive_store, plan, now=300_000, max_calls=1)
    second = await fetch_archive(client, archive_store, plan, now=300_000, max_calls=1)
    # then
    assert (second, client.calls) == ((0, 0), 1)


@pytest.mark.asyncio
async def test_failed_chunk_is_retryable_without_partial_checkpoint(
    archive_store: MarketStore,
) -> None:
    # given
    asset = freeze_top_fifty(archive_store)[0]

    class BrokenClient:
        async def fetch_coin_ohlc(
            self, coin_id: str, timeframe: str, *, start: int, end: int
        ) -> list[list[float]]:
            raise RuntimeError("synthetic failure")

    lock_top_fifty(archive_store)
    plan = archive_plan(
        archive_store, [asset], timeframe="1d", start=86_400, end=172_800, now=300_000
    )
    # when / then
    with pytest.raises(RuntimeError, match="synthetic failure"):
        await fetch_archive(BrokenClient(), archive_store, plan, now=300_000, max_calls=1)
    assert (
        len(
            archive_plan(
                archive_store, [asset], timeframe="1d", start=86_400, end=172_800, now=300_000
            )
        )
        == 1
    )


@pytest.mark.asyncio
async def test_duplicate_or_outside_chunk_is_refused_before_storage(
    archive_store: MarketStore,
) -> None:
    # given
    asset = freeze_top_fifty(archive_store)[0]

    class BrokenClient:
        async def fetch_coin_ohlc(
            self, coin_id: str, timeframe: str, *, start: int, end: int
        ) -> list[list[float]]:
            return [[float(end), 10, 12, 9, 11]]

    lock_top_fifty(archive_store)
    plan = archive_plan(
        archive_store, [asset], timeframe="1d", start=86_400, end=172_800, now=300_000
    )
    # when / then
    with pytest.raises(ValueError, match="outside"):
        await fetch_archive(BrokenClient(), archive_store, plan, now=300_000, max_calls=1)
    assert archive_store.candles_range(asset.id, "1d", start=86_400, end=172_800) == []


@pytest.mark.asyncio
async def test_fractional_timestamp_is_not_silently_truncated(
    archive_store: MarketStore,
) -> None:
    # given
    asset = freeze_top_fifty(archive_store)[0]

    class BrokenClient:
        async def fetch_coin_ohlc(
            self, coin_id: str, timeframe: str, *, start: int, end: int
        ) -> list[list[float]]:
            return [[float(start) + 0.5, 10, 12, 9, 11]]

    lock_top_fifty(archive_store)
    plan = archive_plan(
        archive_store, [asset], timeframe="1d", start=86_400, end=172_800, now=300_000
    )
    # when / then
    with pytest.raises(ValueError, match="invalid candle timestamp"):
        await fetch_archive(BrokenClient(), archive_store, plan, now=300_000, max_calls=1)
