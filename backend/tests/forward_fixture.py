"""Synthetic cache and owner for offline paper tests, never a market allowlist."""

import json
import sqlite3
from dataclasses import replace
from typing import Any

from helpers import encode_address, simple_strategy, trending_bars
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import Interval, PoolMeta, Timeframe
from strategy_lab.ingest.provenance import record_candle_provenance
from strategy_lab.paper import PaperStore
from strategy_lab.strategy.saved import SavedStrategy, SavedStrategyStore

WALLET, OTHER, POOL, BASE, QUOTE = (encode_address(bytes([i]) * 32) for i in range(1, 6))
OWNER = f"wallet:{WALLET}"
STEP = 900
END = 19_600 * 86_400
NOW = END + 20
TF = Timeframe.M15
MARKET = dict(pool_id=POOL, dex="test", base_mint=BASE, quote_mint=QUOTE, decimals=6, fee_bps=25.0)


def document() -> dict[str, Any]:
    doc: dict[str, Any] = json.loads(simple_strategy().canonical())
    doc["sizing"] = {"type": "riskPct", "pct": 0.25}
    doc["stops"] = {"stopLoss": {"type": "percent", "pct": 5}}
    return doc


def seed(db: sqlite3.Connection, *, observed_at: int = NOW - 5) -> SavedStrategy:
    history = trending_bars()
    warmup = [replace(history[i % 20], ts=END + (i - 96) * STEP) for i in range(96)]
    cache = CandleCache(db)
    with PaperStore(db).transaction():
        cache.upsert_pool(
            PoolMeta(
                pool_id=POOL,
                network="solana",
                address=POOL,
                dex="test",
                base_token=BASE,
                quote_token=QUOTE,
                base_symbol="TEST",
            )
        )
        cache.upsert_candles(POOL, TF, [*warmup, replace(history[1], ts=END)])
        cache.record_fetch(POOL, TF, Interval(END - 96 * STEP, END), rows=96)
        record_candle_provenance(db, POOL, TF, warmup, source="coingecko", observed_at=observed_at)
    return SavedStrategyStore(db).create(OWNER, document(), now=END)
