"""Operator-written discovery cache. Public reads never create schema or fetch."""

from __future__ import annotations

import json
import sqlite3
from statistics import median
from typing import Any

from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import PoolMeta
from strategy_lab.ingest.universe_models import (
    DETAIL_TTL,
    DISCOVERY_TTL,
    DiscoveryPage,
    PoolSnapshot,
    canonical_address,
    snapshot_status,
)

NOTICE = (
    "Imported CoinGecko snapshots only, not all Solana pools. Public reads never spend API quota."
)


class UniverseStore:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.db = connection

    def initialise(self) -> None:
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS pool_discovery_pages (
              dataset TEXT NOT NULL, page INTEGER NOT NULL CHECK(page BETWEEN 1 AND 10),
              observed_at INTEGER NOT NULL, payload_json TEXT NOT NULL,
              PRIMARY KEY(dataset, page),
              CHECK(length(CAST(payload_json AS BLOB)) <= 1048576)
            )
        """)

    def available(self) -> bool:
        return (
            self.db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='pool_discovery_pages'"
            ).fetchone()
            is not None
        )

    def save_pool(self, pool: PoolSnapshot) -> None:
        self.db.execute("SAVEPOINT market_pool")
        try:
            self._save_pool(pool)
            self.db.execute("RELEASE market_pool")
        except Exception:
            self.db.execute("ROLLBACK TO market_pool")
            self.db.execute("RELEASE market_pool")
            raise

    def _save_pool(self, pool: PoolSnapshot) -> None:
        CandleCache(self.db).upsert_pool(
            PoolMeta(
                pool_id=pool.pool_id,
                network="solana",
                address=pool.address,
                api_pool_id=f"solana_{pool.address}",
                dex=pool.dex_id,
                base_token=pool.base_token.address,
                quote_token=pool.quote_token.address,
                name=pool.name,
                base_symbol=pool.base_token.symbol,
                quote_symbol=pool.quote_token.symbol,
                created_at=pool.created_at,
                reserve_usd=pool.liquidity_usd,
                volume_h24_usd=pool.volume_h24_usd,
            )
        )
        row = self.db.execute(
            "SELECT meta_json FROM pools WHERE pool_id=?", (pool.pool_id,)
        ).fetchone()
        metadata = json.loads(row["meta_json"])
        previous = metadata.get("market_snapshot", {})
        if previous.get("observed_at", -1) <= pool.observed_at:
            metadata["market_snapshot"] = pool.model_dump(mode="json")
            self.db.execute(
                "UPDATE pools SET meta_json=? WHERE pool_id=?",
                (json.dumps(metadata, allow_nan=False, separators=(",", ":")), pool.pool_id),
            )

    def save_page(
        self, dataset: str, result: DiscoveryPage, *, page: int, observed_at: int
    ) -> None:
        if not 1 <= page <= 10 or (
            dataset not in {"top", "trending", "new"} and not dataset.startswith("search:")
        ):
            raise ValueError("Choose a bounded discovery dataset and page")
        self.db.execute("SAVEPOINT discovery_page")
        try:
            for pool in result.pools:
                self.save_pool(pool)
            if page == 1:
                self.db.execute("DELETE FROM pool_discovery_pages WHERE dataset=?", (dataset,))
            payload = {
                "pools": [pool.pool_id for pool in result.pools],
                "skipped": result.skipped,
                "raw_count": result.raw_count,
            }
            self.db.execute(
                "INSERT INTO pool_discovery_pages VALUES (?,?,?,?) ON CONFLICT(dataset,page) "
                "DO UPDATE SET observed_at=excluded.observed_at,payload_json=excluded.payload_json",
                (dataset, page, observed_at, json.dumps(payload, allow_nan=False)),
            )
            self.db.execute("RELEASE discovery_page")
        except Exception:
            self.db.execute("ROLLBACK TO discovery_page")
            self.db.execute("RELEASE discovery_page")
            raise

    @staticmethod
    def public_pool(pool: PoolSnapshot, *, now: int) -> dict[str, Any]:
        return {
            **pool.model_dump(mode="json"),
            "status": snapshot_status(pool),
            "stale": now - pool.observed_at > DETAIL_TTL,
        }

    def detail(self, pool_id: str, *, now: int) -> dict[str, Any] | None:
        address = canonical_address(pool_id)
        row = self.db.execute(
            "SELECT meta_json FROM pools WHERE network='solana' AND pool_id=?", (address,)
        ).fetchone()
        if row is None:
            return None
        metadata = json.loads(row["meta_json"])
        raw = metadata.get("market_snapshot")
        if raw is None:
            return None
        pool = PoolSnapshot.model_validate(raw)
        if pool.pool_id != address:
            raise ValueError("Stored market identity does not match the selected pool")
        coverage = self.db.execute(
            "SELECT tf,COUNT(*) AS n,MIN(ts) AS first_ts,MAX(ts) AS last_ts "
            "FROM candles WHERE pool_id=? GROUP BY tf ORDER BY tf",
            (address,),
        ).fetchall()
        return {
            "pool": self.public_pool(pool, now=now),
            "cache_only": True,
            "source": "coingecko",
            "as_of": now,
            "history": [dict(row) for row in coverage],
        }

    @staticmethod
    def empty_catalogue(dataset: str) -> dict[str, Any]:
        return {
            "dataset": dataset,
            "network": "solana",
            "source": "coingecko",
            "cache_only": True,
            "available": False,
            "observed_at": None,
            "newest_observation": None,
            "stale": False,
            "pools": [],
            "summary": None,
            "skipped": 0,
            "pages": 0,
            "provider_has_more": False,
            "notice": NOTICE,
            "dexes": [],
        }

    def catalogue(self, dataset: str, *, now: int) -> dict[str, Any]:
        base = self.empty_catalogue(dataset)
        ranked = dataset != "catalogue"
        ids: dict[str, None] = {}
        skipped = 0
        times: list[int] = []
        if ranked:
            if not self.available():
                return base
            pages = self.db.execute(
                "SELECT observed_at,payload_json FROM pool_discovery_pages "
                "WHERE dataset=? ORDER BY page LIMIT 10",
                (dataset,),
            ).fetchall()
            if not pages:
                return base
            base["pages"] = len(pages)
            for row in pages:
                payload = json.loads(row["payload_json"])
                times.append(int(row["observed_at"]))
                skipped += int(payload["skipped"])
                base["provider_has_more"] = int(payload["raw_count"]) >= 20
                for item in payload["pools"]:
                    # Older page records held full snapshots. Only rank and membership
                    # belong to the page. The detail and the table share a single quote.
                    address = item if isinstance(item, str) else item["pool_id"]
                    ids[canonical_address(address)] = None

        rows = self.db.execute(
            """SELECT pool_id, json_extract(meta_json,'$.market_snapshot') AS snapshot,
                      EXISTS(SELECT 1 FROM candles c WHERE c.pool_id=pools.pool_id
                             AND c.tf='15m') AS preview
               FROM pools WHERE network='solana' AND json_valid(meta_json)
                 AND json_type(meta_json,'$.market_snapshot')='object'
                 AND (?=0 OR pool_id IN (SELECT value FROM json_each(?)))
               ORDER BY json_extract(meta_json,'$.market_snapshot.observed_at') DESC, pool_id
               LIMIT 201""",
            (int(ranked), json.dumps(list(ids))),
        ).fetchall()
        if not ranked:
            if not rows:
                return base
            base["provider_has_more"] = len(rows) > 200
            ids = dict.fromkeys(row["pool_id"] for row in rows[:200])
        snapshots = {
            row["pool_id"]: PoolSnapshot.model_validate_json(row["snapshot"]) for row in rows
        }
        if any(pool.pool_id != key for key, pool in snapshots.items()):
            raise ValueError("Stored snapshot belongs to another pool")
        selected = [snapshots[key] for key in ids if key in snapshots]
        skipped += len(ids) - len(selected)
        times.extend(pool.observed_at for pool in selected)
        base["preview_ids"] = [row["pool_id"] for row in rows[:200] if row["preview"]]
        public = [self.public_pool(pool, now=now) for pool in selected]
        volume = [pool.volume_h24_usd for pool in selected if pool.volume_h24_usd is not None]
        liquidity = [pool.liquidity_usd for pool in selected if pool.liquidity_usd is not None]
        ages = [
            (now - pool.created_at) / 86_400 for pool in selected if pool.created_at is not None
        ]
        oldest = min(times)
        base.update(
            available=True,
            pools=public,
            observed_at=oldest,
            newest_observation=max(times),
            stale=now - oldest > DISCOVERY_TTL,
            skipped=skipped,
            dexes=sorted({pool.dex_id for pool in selected if pool.dex_id}),
            summary={
                "pools": len(selected),
                "active": sum(p["status"] == "active" for p in public),
                "inactive": sum(p["status"] == "inactive" for p in public),
                "unknown": sum(p["status"] == "unknown" for p in public),
                "volume_h24_usd": sum(volume) if volume else None,
                "volume_observations": len(volume),
                "liquidity_usd": sum(liquidity) if liquidity else None,
                "liquidity_observations": len(liquidity),
                "median_age_days": median(ages) if ages else None,
                "age_observations": len(ages),
            },
        )
        return base
