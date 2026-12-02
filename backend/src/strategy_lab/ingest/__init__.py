"""Data layer: CoinGecko client, cache, validation and universe resolution."""

from strategy_lab.ingest.client import (
    CoinGeckoClient,
    CoinGeckoError,
    FetchOutcome,
    MissingFixture,
    Purpose,
    candle_checksum,
    summarise_quality,
)
from strategy_lab.ingest.models import (
    Candle,
    CandleFlag,
    Interval,
    PoolMeta,
    PoolQuality,
    Timeframe,
)
from strategy_lab.ingest.universes import (
    ActivitySplit,
    Universe,
    UniverseCriteria,
    make_universe,
    split_by_activity,
)

__all__ = [
    "ActivitySplit",
    "Candle",
    "CandleFlag",
    "CoinGeckoClient",
    "CoinGeckoError",
    "FetchOutcome",
    "Interval",
    "MissingFixture",
    "PoolMeta",
    "PoolQuality",
    "Purpose",
    "Timeframe",
    "Universe",
    "UniverseCriteria",
    "candle_checksum",
    "make_universe",
    "split_by_activity",
    "summarise_quality",
]
