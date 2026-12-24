"""Model Lab: the self-improving research layer over the existing engine.

Staged deliberately. This package starts with the leakage-resistant split
contract every later stage depends on; dataset building, experiment
tracking, the model registry and training jobs land behind it in separate
reviewed slices. Nothing here places an order, changes a risk limit, or
promotes a model by itself.
"""

from strategy_lab.modellab.datasets import (
    COIN_OHLC_MAX_DAYS_PER_CALL,
    DATASET_SCHEMA,
    POOL_OHLCV_ROWS_PER_CALL,
    DatasetSnapshot,
    IngestionEstimate,
    build_snapshot,
    estimate_ingestion_calls,
)
from strategy_lab.modellab.splits import (
    SEGMENT_NAMES,
    ChronologicalSplit,
    Segment,
    WalkForwardFold,
    assert_leakage_free,
    chronological_split,
    walk_forward,
)

__all__ = [
    "COIN_OHLC_MAX_DAYS_PER_CALL",
    "DATASET_SCHEMA",
    "POOL_OHLCV_ROWS_PER_CALL",
    "SEGMENT_NAMES",
    "ChronologicalSplit",
    "DatasetSnapshot",
    "IngestionEstimate",
    "Segment",
    "WalkForwardFold",
    "assert_leakage_free",
    "build_snapshot",
    "chronological_split",
    "estimate_ingestion_calls",
    "walk_forward",
]
