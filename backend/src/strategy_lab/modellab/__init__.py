"""Model Lab: the self-improving research layer over the existing engine.

Staged deliberately. This package starts with the leakage-resistant split
contract every later stage depends on; dataset building, experiment
tracking, the model registry and training jobs land behind it in separate
reviewed slices. Nothing here places an order, changes a risk limit, or
promotes a model by itself.
"""

from strategy_lab.modellab.baselines import (
    BASELINE_NAMES,
    BaselineSummary,
    baseline_strategies,
    evaluate_baselines,
)
from strategy_lab.modellab.build import (
    DatasetBuildError,
    DatasetBuildResult,
    build_dataset_from_cache,
    plan_dataset_build,
)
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
from strategy_lab.modellab.store import (
    MODEL_ACTIONS,
    ExperimentRecord,
    ExperimentState,
    JobState,
    ModelLabStoreError,
    ModelRecord,
    ModelState,
    TrainingJob,
    claim_next_job,
    complete_job,
    create_experiment,
    current_champion,
    enqueue_job,
    fail_job,
    get_dataset,
    get_experiment,
    initialise,
    list_models,
    make_experiment_id,
    model_events,
    register_model,
    save_dataset,
    transition_model,
)

__all__ = [
    "BASELINE_NAMES",
    "COIN_OHLC_MAX_DAYS_PER_CALL",
    "DATASET_SCHEMA",
    "MODEL_ACTIONS",
    "POOL_OHLCV_ROWS_PER_CALL",
    "SEGMENT_NAMES",
    "BaselineSummary",
    "ChronologicalSplit",
    "DatasetBuildError",
    "DatasetBuildResult",
    "DatasetSnapshot",
    "ExperimentRecord",
    "ExperimentState",
    "IngestionEstimate",
    "JobState",
    "ModelLabStoreError",
    "ModelRecord",
    "ModelState",
    "Segment",
    "TrainingJob",
    "WalkForwardFold",
    "assert_leakage_free",
    "baseline_strategies",
    "build_dataset_from_cache",
    "build_snapshot",
    "chronological_split",
    "claim_next_job",
    "complete_job",
    "create_experiment",
    "current_champion",
    "enqueue_job",
    "estimate_ingestion_calls",
    "evaluate_baselines",
    "fail_job",
    "get_dataset",
    "get_experiment",
    "initialise",
    "list_models",
    "make_experiment_id",
    "model_events",
    "plan_dataset_build",
    "register_model",
    "save_dataset",
    "transition_model",
    "walk_forward",
]
