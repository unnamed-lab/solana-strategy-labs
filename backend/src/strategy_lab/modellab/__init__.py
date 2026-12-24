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
from strategy_lab.modellab.features import (
    FEATURE_MATRIX_SCHEMA,
    FeatureMatrix,
    FeatureSpec,
    build_features,
)
from strategy_lab.modellab.labels import (
    AlignedSamples,
    ForwardLabels,
    align_samples,
    forward_labels,
)
from strategy_lab.modellab.models import (
    MODEL_FAMILY,
    ModelTrainingResult,
    train_signal_quality,
)
from strategy_lab.modellab.regime import (
    REGIME_FEATURE_SPECS,
    RegimeConfig,
    classify_regime,
    classify_series,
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
    "FEATURE_MATRIX_SCHEMA",
    "MODEL_ACTIONS",
    "MODEL_FAMILY",
    "POOL_OHLCV_ROWS_PER_CALL",
    "REGIME_FEATURE_SPECS",
    "SEGMENT_NAMES",
    "AlignedSamples",
    "BaselineSummary",
    "ChronologicalSplit",
    "DatasetBuildError",
    "DatasetBuildResult",
    "DatasetSnapshot",
    "ExperimentRecord",
    "ExperimentState",
    "FeatureMatrix",
    "FeatureSpec",
    "ForwardLabels",
    "IngestionEstimate",
    "JobState",
    "ModelLabStoreError",
    "ModelRecord",
    "ModelState",
    "ModelTrainingResult",
    "RegimeConfig",
    "Segment",
    "TrainingJob",
    "WalkForwardFold",
    "align_samples",
    "assert_leakage_free",
    "baseline_strategies",
    "build_dataset_from_cache",
    "build_features",
    "build_snapshot",
    "chronological_split",
    "claim_next_job",
    "classify_regime",
    "classify_series",
    "complete_job",
    "create_experiment",
    "current_champion",
    "enqueue_job",
    "estimate_ingestion_calls",
    "evaluate_baselines",
    "fail_job",
    "forward_labels",
    "get_dataset",
    "get_experiment",
    "initialise",
    "list_models",
    "make_experiment_id",
    "model_events",
    "plan_dataset_build",
    "register_model",
    "save_dataset",
    "train_signal_quality",
    "transition_model",
    "walk_forward",
]
