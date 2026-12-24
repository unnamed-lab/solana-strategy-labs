"""Cache-first dataset builds for Model Lab experiments (ML-02).

A build reads only what the existing ingestion already stored (pool cache
or coin `market_candles`), binds the exact bars into a snapshot via
`modellab/datasets.py`, and stores it idempotently. It makes no provider
calls: refreshing the cache stays with the existing guarded history
loaders, and `plan_dataset_build` prices that refresh (cold-cache calls)
before anyone spends a credit.

Scope is deliberately CoinGecko pool and crypto-asset datasets. Stock and
forex snapshots wait for exchange-calendar semantics (reason code R10);
refusing here beats labelling chart-only rows as backtestable datasets.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.datasets import coin_id_of
from strategy_lab.modellab.datasets import (
    DatasetKind,
    DatasetSnapshot,
    EstimateSource,
    IngestionEstimate,
    build_snapshot,
    estimate_ingestion_calls,
)
from strategy_lab.modellab.store import initialise, save_dataset
from strategy_lab.timeframes import Timeframe

__all__ = [
    "DatasetBuildError",
    "DatasetBuildResult",
    "build_dataset_from_cache",
    "plan_dataset_build",
]


class DatasetBuildError(ValueError):
    """A plain refusal the dry-run or builder surface can show as-is."""


@dataclass(frozen=True, slots=True)
class DatasetBuildResult:
    snapshot: DatasetSnapshot
    estimate: IngestionEstimate
    inserted: bool

    def document(self) -> dict[str, object]:
        return {
            "snapshot": self.snapshot.document(),
            "estimate": self.estimate.document(),
            "inserted": self.inserted,
            "providerCallsMade": 0,
        }


def plan_dataset_build(
    *,
    kind: str,
    timeframe: Timeframe,
    window_start: int,
    window_end: int,
    instrument_count: int = 1,
) -> IngestionEstimate:
    """Cold-cache call estimate for refreshing one dataset kind. No calls made."""
    source: EstimateSource
    if kind == "asset":
        source = "coin_ohlc"
    elif kind == "pool":
        source = "pool_ohlcv"
    else:
        raise DatasetBuildError(
            "Estimates cover CoinGecko pool and crypto-asset datasets only; "
            "stock and forex need calendar semantics first (R10)"
        )
    return estimate_ingestion_calls(
        source=source,
        timeframe=timeframe,
        instrument_count=instrument_count,
        window_start=window_start,
        window_end=window_end,
    )


def build_dataset_from_cache(
    connection: sqlite3.Connection,
    *,
    instrument_id: str,
    kind: str,
    provider: str,
    timeframe: Timeframe,
    window_start: int,
    window_end: int,
    now: int,
    allow_gaps: bool = True,
) -> DatasetBuildResult:
    """Bind cached bars into a stored snapshot. Makes zero provider calls."""
    if provider != "coingecko":
        raise DatasetBuildError("This builder covers CoinGecko datasets only")
    if kind not in ("pool", "asset"):
        raise DatasetBuildError(
            "Stock and forex datasets are refused until exchange-calendar "
            "semantics exist (R10); use pool or crypto-asset kinds"
        )
    estimate = plan_dataset_build(
        kind=kind,
        timeframe=timeframe,
        window_start=window_start,
        window_end=window_end,
    )
    cache = CandleCache(connection)
    snapshot_kind: DatasetKind
    if kind == "pool":
        snapshot_kind = "pool"
        bars = cache.read_candles(instrument_id, timeframe, start=window_start, end=window_end)
        volume_unit = "usd"
    else:
        snapshot_kind = "asset"
        coin_id = coin_id_of(instrument_id)
        if coin_id is None:
            raise DatasetBuildError("Asset instruments must use the coin:<coin_id> form")
        bars = cache.read_coin_candles(coin_id, timeframe, start=window_start, end=window_end)
        volume_unit = "unavailable"
    if not bars:
        raise DatasetBuildError(
            f"No cached bars for {instrument_id} in this window. Load history with the "
            f"existing history loaders first (cold-cache estimate: "
            f"{estimate.total_calls} call(s)); this builder never fetches."
        )
    snapshot = build_snapshot(
        bars,
        instrument_id=instrument_id,
        kind=snapshot_kind,
        provider=provider,
        timeframe=timeframe,
        window_start=window_start,
        window_end=window_end,
        volume_unit=volume_unit,
    )
    if not allow_gaps and snapshot.gap_count:
        raise DatasetBuildError(
            f"Dataset window has {snapshot.gap_count} missing interval(s); "
            "refusing instead of shortening the window. Rebuild with allow_gaps "
            "only when the experiment record accepts counted gaps."
        )
    initialise(connection)
    inserted = save_dataset(connection, snapshot, now=now)
    return DatasetBuildResult(snapshot=snapshot, estimate=estimate, inserted=inserted)
