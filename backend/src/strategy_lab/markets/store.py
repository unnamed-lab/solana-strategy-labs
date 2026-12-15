"""Separate market tables. Only explicit operator imports initialise this schema."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass

from strategy_lab.markets.models import (
    MAX_TIMESTAMP,
    TIMEFRAMES,
    AssetKind,
    MarketAsset,
    MarketCandle,
    VolumeUnit,
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS market_assets (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    provider TEXT NOT NULL,
    symbol TEXT NOT NULL,
    name TEXT NOT NULL,
    exchange TEXT,
    rank INTEGER,
    updated_at INTEGER NOT NULL,
    payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS market_assets_kind ON market_assets(kind, symbol, id);
CREATE TABLE IF NOT EXISTS market_candles (
    asset_id TEXT NOT NULL REFERENCES market_assets(id),
    timeframe TEXT NOT NULL,
    ts INTEGER NOT NULL,
    o REAL NOT NULL, h REAL NOT NULL, l REAL NOT NULL, c REAL NOT NULL,
    v REAL,
    provider TEXT NOT NULL,
    retrieved_at INTEGER NOT NULL,
    volume_unit TEXT NOT NULL,
    PRIMARY KEY (asset_id, timeframe, ts)
);
CREATE TABLE IF NOT EXISTS market_request_ledger (
    request_id INTEGER PRIMARY KEY,
    ts INTEGER NOT NULL,
    provider TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    params_hash TEXT NOT NULL,
    status INTEGER,
    outcome TEXT NOT NULL
);
"""


def initialise(connection: sqlite3.Connection) -> None:
    """Called by the operator command, never a constructor or a public route."""
    connection.executescript(_SCHEMA)


@dataclass(frozen=True)
class CandlePage:
    candles: list[MarketCandle]
    has_more: bool
    retrieved_at: int | None
    volume_unit: VolumeUnit


class MarketStore:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def available(self) -> bool:
        names = {
            row[0]
            for row in self.connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' "
                "AND name IN ('market_assets', 'market_candles', 'market_request_ledger')"
            )
        }
        return len(names) == 3

    def save_assets(self, assets: Sequence[MarketAsset], *, replace_crypto: bool = False) -> None:
        if replace_crypto and (not assets or any(asset.kind != "crypto" for asset in assets)):
            raise ValueError("A top-100 replacement requires a non-empty crypto catalogue")
        with self.connection:
            if replace_crypto:
                self.connection.execute("DELETE FROM market_assets WHERE kind = 'crypto'")
            self.connection.executemany(
                "INSERT INTO market_assets "
                "(id,kind,provider,symbol,name,exchange,rank,updated_at,payload) "
                "VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                "symbol=excluded.symbol,name=excluded.name,exchange=excluded.exchange,"
                "rank=excluded.rank,updated_at=excluded.updated_at,payload=excluded.payload",
                [
                    (
                        asset.id,
                        asset.kind,
                        asset.provider,
                        asset.symbol,
                        asset.name,
                        asset.exchange,
                        asset.rank,
                        asset.updated_at,
                        asset.model_dump_json(),
                    )
                    for asset in assets
                ],
            )

    def asset(self, asset_id: str) -> MarketAsset | None:
        row = self.connection.execute(
            "SELECT payload FROM market_assets WHERE id = ?", (asset_id,)
        ).fetchone()
        return MarketAsset.model_validate_json(row[0]) if row is not None else None

    def search(
        self,
        *,
        kind: AssetKind | None = None,
        query: str = "",
        exchange: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[MarketAsset], int]:
        if not 1 <= limit <= 100 or not 0 <= offset <= 10000:
            raise ValueError("Catalogue page is outside the supported bounds")
        if len(query) > 100 or (exchange is not None and len(exchange) > 100):
            raise ValueError("Catalogue search exceeds 100 characters")
        parameters = (kind, kind, query, query, query, query, exchange, exchange)
        total = int(
            self.connection.execute(
                "SELECT COUNT(*) FROM market_assets WHERE (? IS NULL OR kind = ?) "
                "AND (instr(lower(symbol), lower(?)) > 0 OR instr(lower(name), lower(?)) > 0 "
                "OR instr(lower(id), lower(?)) > 0 "
                "OR instr(lower(json_extract(payload, '$.provider_asset_id')), lower(?)) > 0) "
                "AND (? IS NULL OR lower(exchange) = lower(?))",
                parameters,
            ).fetchone()[0]
        )
        rows = self.connection.execute(
            "SELECT payload FROM market_assets WHERE (? IS NULL OR kind = ?) "
            "AND (instr(lower(symbol), lower(?)) > 0 OR instr(lower(name), lower(?)) > 0 "
            "OR instr(lower(id), lower(?)) > 0 "
            "OR instr(lower(json_extract(payload, '$.provider_asset_id')), lower(?)) > 0) "
            "AND (? IS NULL OR lower(exchange) = lower(?)) "
            "ORDER BY CASE WHEN rank IS NULL THEN 1 ELSE 0 END,rank,symbol,id LIMIT ? OFFSET ?",
            [*parameters, limit, offset],
        ).fetchall()
        return [MarketAsset.model_validate_json(row[0]) for row in rows], total

    def counts(self, kind: AssetKind) -> tuple[int, int | None]:
        count, updated_at = self.connection.execute(
            "SELECT COUNT(*), MAX(updated_at) FROM market_assets WHERE kind = ?", (kind,)
        ).fetchone()
        return int(count), int(updated_at) if updated_at is not None else None

    def save_candles(
        self,
        asset: MarketAsset,
        timeframe: str,
        candles: Sequence[MarketCandle],
        *,
        retrieved_at: int,
        volume_unit: VolumeUnit,
    ) -> int:
        if timeframe not in TIMEFRAMES or not 1 <= retrieved_at <= MAX_TIMESTAMP:
            raise ValueError("Unsupported timeframe or retrieval timestamp")
        if asset.kind == "crypto" and timeframe not in {"1h", "1d"}:
            raise ValueError("CoinGecko crypto charts support explicit 1h or 1d imports only")
        if asset.kind != "crypto" and timeframe == "1d":
            raise ValueError("Twelve Data daily charts require exchange-calendar semantics")
        if asset.kind == "crypto" and any(bar.v is not None for bar in candles):
            raise ValueError("CoinGecko OHLC does not report candle volume")
        if len(candles) > 5000:
            raise ValueError("A historical import is limited to 5000 bars")
        if any(bar.ts + TIMEFRAMES[timeframe][1] + 15 > retrieved_at for bar in candles):
            raise ValueError("A historical import contains an incomplete bar")
        before = self.connection.total_changes
        with self.connection:
            self.connection.executemany(
                "INSERT INTO market_candles "
                "(asset_id,timeframe,ts,o,h,l,c,v,provider,retrieved_at,volume_unit) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(asset_id,timeframe,ts) DO NOTHING",
                [
                    (
                        asset.id,
                        timeframe,
                        bar.ts,
                        bar.o,
                        bar.h,
                        bar.l,
                        bar.c,
                        bar.v,
                        asset.provider,
                        retrieved_at,
                        volume_unit,
                    )
                    for bar in candles
                ],
            )
        return self.connection.total_changes - before

    def candles(
        self,
        asset_id: str,
        timeframe: str,
        *,
        before: int | None = None,
        limit: int = 500,
    ) -> CandlePage:
        if timeframe not in TIMEFRAMES or not 1 <= limit <= 1000:
            raise ValueError("Unsupported chart timeframe or page size")
        if before is not None and not 1 <= before <= MAX_TIMESTAMP:
            raise ValueError("Invalid chart cursor")
        rows = self.connection.execute(
            "SELECT ts,o,h,l,c,v,retrieved_at,volume_unit FROM market_candles "
            "WHERE asset_id = ? AND timeframe = ? AND ts < ? ORDER BY ts DESC LIMIT ?",
            (asset_id, timeframe, before or MAX_TIMESTAMP, limit + 1),
        ).fetchall()
        has_more = len(rows) > limit
        selected = list(reversed(rows[:limit]))
        candles = [
            MarketCandle(ts=row[0], o=row[1], h=row[2], l=row[3], c=row[4], v=row[5])
            for row in selected
        ]
        units = {row[7] for row in selected}
        unit: VolumeUnit = "unknown"
        if units == {"shares"}:
            unit = "shares"
        elif units == {"base"}:
            unit = "base"
        elif not any(bar.v is not None for bar in candles):
            unit = "unavailable"
        return CandlePage(candles, has_more, max((row[6] for row in selected), default=None), unit)

    def candles_range(
        self, asset_id: str, timeframe: str, *, start: int, end: int
    ) -> list[MarketCandle]:
        """Stored bars in the half-open range, ascending. Reads only."""
        if timeframe not in TIMEFRAMES:
            raise ValueError("Unsupported chart timeframe")
        if not 0 <= start < end:
            raise ValueError("Choose a non-empty range")
        rows = self.connection.execute(
            "SELECT ts,o,h,l,c,v FROM market_candles "
            "WHERE asset_id = ? AND timeframe = ? AND ts >= ? AND ts < ? ORDER BY ts",
            (asset_id, timeframe, start, end),
        ).fetchall()
        return [
            MarketCandle(ts=row[0], o=row[1], h=row[2], l=row[3], c=row[4], v=row[5])
            for row in rows
        ]

    def coverage(self, asset_ids: Sequence[str]) -> dict[str, dict[str, dict[str, int | None]]]:
        """Per-asset stored-history bounds. Absence means unknown, not zero."""
        if not asset_ids:
            return {}
        rows = [
            (asset_id, *row)
            for asset_id in asset_ids
            for row in self.connection.execute(
                "SELECT timeframe, COUNT(*), MIN(ts), MAX(ts), MAX(retrieved_at) "
                "FROM market_candles WHERE asset_id = ? GROUP BY timeframe",
                (asset_id,),
            ).fetchall()
        ]
        result: dict[str, dict[str, dict[str, int | None]]] = {}
        for asset_id, timeframe, count, first_ts, last_ts, retrieved_at in rows:
            result.setdefault(str(asset_id), {})[str(timeframe)] = {
                "candles": int(count),
                "first_ts": int(first_ts) if first_ts is not None else None,
                "last_ts": int(last_ts) if last_ts is not None else None,
                "retrieved_at": int(retrieved_at) if retrieved_at is not None else None,
            }
        return result

    def record_attempt(
        self,
        *,
        ts: int,
        endpoint: str,
        params: dict[str, str | int],
        status: int | None,
        outcome: str,
    ) -> None:
        params_hash = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()
        with self.connection:
            self.connection.execute(
                "INSERT INTO market_request_ledger "
                "(ts,provider,endpoint,params_hash,status,outcome) VALUES (?,?,?,?,?,?)",
                (ts, "twelvedata", endpoint, params_hash, status, outcome),
            )
