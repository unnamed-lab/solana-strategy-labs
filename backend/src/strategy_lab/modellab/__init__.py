"""Model Lab: the self-improving research layer over the existing engine.

Staged deliberately. This package starts with the leakage-resistant split
contract every later stage depends on; dataset building, experiment
tracking, the model registry and training jobs land behind it in separate
reviewed slices. Nothing here places an order, changes a risk limit, or
promotes a model by itself.
"""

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
    "SEGMENT_NAMES",
    "ChronologicalSplit",
    "Segment",
    "WalkForwardFold",
    "assert_leakage_free",
    "chronological_split",
    "walk_forward",
]
