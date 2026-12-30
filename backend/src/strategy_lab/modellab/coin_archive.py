"""Coin-only historical OHLC archive, with offline planning and durable checkpoints.

No provider client is constructed here. The operator must approve a bounded plan
and supply the existing guarded CoinGeckoClient when use is authorised.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from strategy_lab.markets.models import MarketAsset, MarketCandle
from strategy_lab.markets.store import MarketStore

_STEPS = {"1h": 3_600, "1d": 86_400}
_MAX_SPANS = {"1h": 31 * 86_400, "1d": 180 * 86_400}
_ANCHORS = ("bitcoin", "ethereum", "solana", "ripple")


class CoinArchiveClient(Protocol):
    async def fetch_coin_ohlc(
        self, coin_id: str, timeframe: str, *, start: int, end: int
    ) -> list[list[float]]: ...


@dataclass(frozen=True)
class ArchiveChunk:
    asset: MarketAsset
    timeframe: str
    start: int
    end: int

    @property
    def coin_id(self) -> str:
        return str(self.asset.provider_asset_id)


def initialise_archive(connection: sqlite3.Connection) -> None:
    """Create only the additive archive checkpoint table, never touch candles."""
    connection.execute(
        "CREATE TABLE IF NOT EXISTS coin_archive_chunks ("
        "asset_id TEXT NOT NULL, timeframe TEXT NOT NULL, "
        "start_ts INTEGER NOT NULL, end_ts INTEGER NOT NULL, "
        "completed_at INTEGER NOT NULL, rows_seen INTEGER NOT NULL, "
        "PRIMARY KEY (asset_id, timeframe, start_ts, end_ts))"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS coin_archive_universe ("
        "position INTEGER PRIMARY KEY, payload TEXT NOT NULL)"
    )


def freeze_top_fifty(store: MarketStore) -> tuple[MarketAsset, ...]:
    """Require a complete, same-date ranked catalogue; never resolve by ticker."""
    if store.connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='coin_archive_universe'"
    ).fetchone():
        locked = store.connection.execute(
            "SELECT payload FROM coin_archive_universe ORDER BY position"
        ).fetchall()
        if locked:
            if len(locked) != 50:
                raise ValueError("Incomplete locked coin archive universe")
            return tuple(MarketAsset.model_validate_json(row[0]) for row in locked)
    rows = store.connection.execute(
        "SELECT payload, updated_at FROM market_assets WHERE kind = 'crypto' "
        "AND rank BETWEEN 1 AND 50 ORDER BY rank"
    ).fetchall()
    assets = [MarketAsset.model_validate_json(row[0]) for row in rows]
    if [asset.rank for asset in assets] != list(range(1, 51)):
        raise ValueError("A complete ranked top-50 catalogue is required")
    if len({int(row[1]) for row in rows}) != 1:
        raise ValueError("All ranks must come from the same catalogue snapshot")
    by_id = {asset.provider_asset_id: asset for asset in assets}
    if any(coin_id not in by_id for coin_id in _ANCHORS):
        raise ValueError("Ranked top 50 must contain BTC, ETH, SOL and XRP coin IDs")
    return tuple(by_id[coin_id] for coin_id in _ANCHORS) + tuple(
        asset for asset in assets if asset.provider_asset_id not in _ANCHORS
    )


def lock_top_fifty(store: MarketStore) -> tuple[MarketAsset, ...]:
    """Pin immutable membership before any request; a catalogue refresh cannot rewrite it."""
    assets = freeze_top_fifty(store)
    with store.connection:
        store.connection.executemany(
            "INSERT OR IGNORE INTO coin_archive_universe (position, payload) VALUES (?,?)",
            [(position, asset.model_dump_json()) for position, asset in enumerate(assets)],
        )
    return freeze_top_fifty(store)


def archive_plan(
    store: MarketStore,
    assets: Sequence[MarketAsset],
    *,
    timeframe: str,
    start: int,
    end: int,
    now: int,
) -> tuple[ArchiveChunk, ...]:
    """Plan missing chunks in rounds across assets, without guessing sparse gaps.

    A complete local chunk needs no request. A successfully fetched sparse or
    empty chunk is checkpointed so a rerun does not repeatedly bill for it.
    """
    step = _STEPS.get(timeframe)
    if step is None or start < step or end <= start or start % step or end % step:
        raise ValueError("Choose aligned, positive 1h or 1d coin OHLC bounds")
    if end + 15 > now:
        raise ValueError("Archive window includes an incomplete candle")
    if len({asset.id for asset in assets}) != len(assets) or any(
        asset.kind != "crypto" or asset.provider != "coingecko" for asset in assets
    ):
        raise ValueError("Archive assets must be unique canonical CoinGecko coins")
    span = _MAX_SPANS[timeframe]
    rounds: list[list[ArchiveChunk]] = []
    cursor = start
    while cursor < end:
        boundary = min(cursor + span, end)
        rounds.append([ArchiveChunk(asset, timeframe, cursor, boundary) for asset in assets])
        cursor = boundary
    pending: list[ArchiveChunk] = []
    has_checkpoints = (
        store.connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='coin_archive_chunks'"
        ).fetchone()
        is not None
    )
    for group in rounds:
        for chunk in group:
            intervals = (
                store.connection.execute(
                    "SELECT start_ts,end_ts FROM coin_archive_chunks "
                    "WHERE asset_id=? AND timeframe=? "
                    "AND start_ts < ? AND end_ts > ? ORDER BY start_ts",
                    (chunk.asset.id, timeframe, chunk.end, chunk.start),
                ).fetchall()
                if has_checkpoints
                else []
            )
            cursor = chunk.start
            for covered_start, covered_end in [*intervals, (chunk.end, chunk.end)]:
                uncovered_end = min(chunk.end, covered_start)
                if uncovered_end > cursor:
                    count = store.connection.execute(
                        "SELECT COUNT(*) FROM market_candles WHERE asset_id=? AND timeframe=? "
                        "AND ts >= ? AND ts < ? AND ts % ? = 0",
                        (chunk.asset.id, timeframe, cursor, uncovered_end, step),
                    ).fetchone()[0]
                    if int(count) != (uncovered_end - cursor) // step:
                        pending.append(ArchiveChunk(chunk.asset, timeframe, cursor, uncovered_end))
                cursor = max(cursor, covered_end)
                if cursor >= chunk.end:
                    break
    return tuple(pending)


async def fetch_archive(
    client: CoinArchiveClient,
    store: MarketStore,
    chunks: Sequence[ArchiveChunk],
    *,
    now: int,
    max_calls: int,
) -> tuple[int, int]:
    """Execute at most max_calls requests, persisting each completed chunk.

    Returns (attempts, newly stored candles). Propagates failures so callers
    stop rather than silently burning quota; a retry reuses saved rows.
    """
    if not 1 <= max_calls <= 2_000 or len(chunks) > max_calls:
        raise ValueError("Approve a bounded archive plan of at most 2,000 calls")
    locked = freeze_top_fifty(store)
    locked_ids = {asset.id for asset in locked}
    if (
        not store.connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='coin_archive_universe'"
        ).fetchone()
        or store.connection.execute("SELECT COUNT(*) FROM coin_archive_universe").fetchone()[0]
        != 50
    ):
        raise ValueError("Lock the top-50 archive universe before provider requests")
    written = 0
    attempts = 0
    for chunk in chunks:
        if chunk.asset.id not in locked_ids:
            raise ValueError("Archive chunk is outside the locked coin universe")
        step = _STEPS.get(chunk.timeframe)
        if (
            step is None
            or chunk.end <= chunk.start
            or chunk.end - chunk.start > _MAX_SPANS[chunk.timeframe]
        ):
            raise ValueError("Invalid coin archive chunk")
        if chunk.end + 15 > now:
            raise ValueError("Archive window includes an incomplete candle")
        remaining = archive_plan(
            store,
            [chunk.asset],
            timeframe=chunk.timeframe,
            start=chunk.start,
            end=chunk.end,
            now=now,
        )
        if not remaining:
            continue
        if len(remaining) != 1 or remaining[0] != chunk:
            raise ValueError("Archive plan changed; replan before requesting a partial chunk")
        attempts += 1
        rows = await client.fetch_coin_ohlc(
            chunk.coin_id, chunk.timeframe, start=chunk.start, end=chunk.end
        )
        if any(
            len(row) != 5 or not isinstance(row[0], (int, float)) or not float(row[0]).is_integer()
            for row in rows
        ):
            raise ValueError("Coin OHLC response has an invalid candle timestamp or shape")
        timestamps = [int(row[0]) for row in rows]
        if any(ts < chunk.start or ts >= chunk.end or ts % step for ts in timestamps):
            raise ValueError("Coin OHLC response contains a candle outside its aligned chunk")
        if timestamps != sorted(set(timestamps)):
            raise ValueError("Coin OHLC response has duplicate or unordered timestamps")
        bars = [
            MarketCandle(ts=ts, o=row[1], h=row[2], l=row[3], c=row[4])
            for ts, row in zip(timestamps, rows, strict=True)
        ]
        written += store.save_candles(
            chunk.asset, chunk.timeframe, bars, retrieved_at=now, volume_unit="unavailable"
        )
        with store.connection:
            store.connection.execute(
                "INSERT INTO coin_archive_chunks "
                "(asset_id,timeframe,start_ts,end_ts,completed_at,rows_seen) "
                "VALUES (?,?,?,?,?,?) ON CONFLICT DO NOTHING",
                (chunk.asset.id, chunk.timeframe, chunk.start, chunk.end, now, len(bars)),
            )
    return attempts, written


def main(argv: Sequence[str] | None = None) -> int:
    """Report a frozen existing top-50 and missing OHLC calls, with no writes or network."""
    parser = argparse.ArgumentParser(description="Offline coin-only archive preflight")
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--start", required=True, help="UTC YYYY-MM-DD, inclusive")
    parser.add_argument("--end", required=True, help="UTC YYYY-MM-DD, exclusive")
    parser.add_argument("--now", type=int, default=int(datetime.now(UTC).timestamp()))
    args = parser.parse_args(argv)
    start = int(datetime.strptime(args.start, "%Y-%m-%d").replace(tzinfo=UTC).timestamp())
    end = int(datetime.strptime(args.end, "%Y-%m-%d").replace(tzinfo=UTC).timestamp())
    connection = sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        store = MarketStore(connection)
        assets = freeze_top_fifty(store)
        hourly = archive_plan(store, assets, timeframe="1h", start=start, end=end, now=args.now)
        daily = archive_plan(store, assets, timeframe="1d", start=start, end=end, now=args.now)
        print(
            json.dumps(
                {
                    "source": "stored rank snapshot; no provider request",
                    "snapshotTime": assets[0].updated_at,
                    "assets": [
                        {"id": asset.provider_asset_id, "rank": asset.rank} for asset in assets
                    ],
                    "pendingHourlyCalls": len(hourly),
                    "pendingDailyCalls": len(daily),
                    "windowStart": start,
                    "windowEnd": end,
                    "providerCallsMade": 0,
                },
                indent=2,
            )
        )
        return 0
    finally:
        connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
