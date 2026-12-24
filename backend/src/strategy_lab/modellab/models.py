# mypy: disable-error-code="import-untyped"
# scikit-learn (optional ml extra) ships no py.typed marker; imports are lazy
# and tests skip when the extra is absent. See DECISIONS 2026-12-24 (ML-03b).
"""Signal-quality model: calibrated logistic regression (ML-03b, Stage C).

The model estimates P(favourable) for the labelled samples built by
`labels.py`. Training uses only the ML-01 train segment; validation is
reported for selection and the test segment (final holdout) is reported
once, untouched by fitting. Calibration is measured, not asserted:
Brier score against the prevalence baseline and binned observed rates
sit beside accuracy-style numbers in the result document.

scikit-learn is an optional extra (`pip install .[ml]`); it is imported
lazily inside training so the package imports without it, and tests for
this module skip cleanly when it is absent.
"""

from __future__ import annotations

import hashlib
import math
import pickle
from dataclasses import dataclass
from typing import Any

from strategy_lab.modellab.labels import AlignedSamples
from strategy_lab.modellab.splits import ChronologicalSplit

__all__ = [
    "MODEL_FAMILY",
    "ModelTrainingResult",
    "train_signal_quality",
]

MODEL_FAMILY = "logistic-regression-v1"


@dataclass(frozen=True, slots=True)
class ModelTrainingResult:
    document: dict[str, object]
    artifact_hash: str
    artifact: bytes


def _segment_metrics(
    y_true: list[int], probabilities: list[float], *, threshold: float = 0.5
) -> dict[str, object]:
    n = len(y_true)
    prevalence = sum(y_true) / n if n else 0.0
    predicted = [1 if p >= threshold else 0 for p in probabilities]
    correct = sum(1 for actual, guess in zip(y_true, predicted, strict=True) if actual == guess)
    true_positive = sum(1 for a, g in zip(y_true, predicted, strict=True) if a == 1 and g == 1)
    false_positive = sum(1 for a, g in zip(y_true, predicted, strict=True) if a == 0 and g == 1)
    false_negative = sum(1 for a, g in zip(y_true, predicted, strict=True) if a == 1 and g == 0)
    precision = (
        true_positive / (true_positive + false_positive)
        if (true_positive + false_positive)
        else 0.0
    )
    recall = (
        true_positive / (true_positive + false_negative)
        if (true_positive + false_negative)
        else 0.0
    )
    brier = (
        sum((p - actual) ** 2 for actual, p in zip(y_true, probabilities, strict=True)) / n
        if n
        else 0.0
    )
    baseline_brier = sum((prevalence - actual) ** 2 for actual in y_true) / n if n else 0.0
    return {
        "n": n,
        "prevalence": prevalence,
        "accuracy": correct / n if n else 0.0,
        "precision": precision,
        "recall": recall,
        "brier": brier,
        "prevalenceBrier": baseline_brier,
    }


def _calibration_bins(
    y_true: list[int], probabilities: list[float], *, bins: int = 5
) -> list[dict[str, object]]:
    output: list[dict[str, object]] = []
    for bin_index in range(bins):
        low = bin_index / bins
        high = (bin_index + 1) / bins
        members = [
            (actual, p)
            for actual, p in zip(y_true, probabilities, strict=True)
            if low <= p < high or (bin_index == bins - 1 and p == 1.0)
        ]
        if not members:
            continue
        output.append(
            {
                "bin": bin_index,
                "low": low,
                "high": high,
                "n": len(members),
                "meanPredicted": sum(p for _, p in members) / len(members),
                "observedRate": sum(a for a, _ in members) / len(members),
            }
        )
    return output


def train_signal_quality(
    samples: AlignedSamples,
    split: ChronologicalSplit,
    *,
    seed: int,
) -> ModelTrainingResult:
    """Fit on the train segment only; report validation and untouched test."""
    try:
        import sklearn
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import StandardScaler
    except ImportError as exc:  # pragma: no cover - exercised only without the ml extra
        raise RuntimeError(
            "Signal-quality training needs the ml extra: pip install '.[ml]' in backend/"
        ) from exc

    if split.total_bars != len(samples):
        raise ValueError(
            "Split was built for a different sample count than the aligned samples; "
            "build it over len(samples) so purge and embargo apply to sample positions"
        )
    if not math.isfinite(seed):
        raise ValueError("seed must be finite")

    import numpy as np

    matrix = np.asarray(samples.rows, dtype=float)
    targets = np.asarray(samples.favourable, dtype=int)
    segments: dict[str, Any] = {}
    slices: dict[str, slice] = {}
    probabilities_by_segment: dict[str, list[float]] = {}
    y_by_segment: dict[str, list[int]] = {}
    for segment in split.segments:
        slices[segment.name] = slice(segment.start, segment.end)
        y_by_segment[segment.name] = [int(v) for v in targets[segment.start : segment.end]]

    train_targets = y_by_segment["train"]
    if len(set(train_targets)) < 2:
        raise ValueError(
            "Training segment has a single class; a signal-quality model cannot "
            "learn a probability from one outcome. Lengthen the series or widen segments."
        )

    pipeline = Pipeline(
        [
            ("scale", StandardScaler()),
            (
                "model",
                LogisticRegression(
                    max_iter=1000,
                    class_weight="balanced",
                    random_state=seed,
                ),
            ),
        ]
    )
    train_slice = slices["train"]
    pipeline.fit(matrix[train_slice], targets[train_slice])

    for name in ("validation", "test"):
        segment_slice = slices[name]
        if segment_slice.stop is None or segment_slice.start is None:
            continue
        if segment_slice.stop <= segment_slice.start:
            probabilities_by_segment[name] = []
            continue
        probabilities = pipeline.predict_proba(matrix[segment_slice])[:, 1]
        probabilities_by_segment[name] = [float(p) for p in probabilities]

    for name, probabilities in probabilities_by_segment.items():
        segments[name] = _segment_metrics(y_by_segment[name], probabilities)
    segments["train"] = _segment_metrics(
        train_targets,
        [float(p) for p in pipeline.predict_proba(matrix[train_slice])[:, 1]],
    )

    artifact = pickle.dumps(pipeline, protocol=4)
    document: dict[str, object] = {
        "family": MODEL_FAMILY,
        "sklearnVersion": sklearn.__version__,
        "seed": seed,
        "features": list(samples.feature_names),
        "classWeight": "balanced",
        "split": split.document(),
        "labels": {
            "horizonBars": samples.horizon_bars,
            "roundTripCostBps": samples.round_trip_cost_bps,
        },
        "segments": segments,
        "testCalibration": _calibration_bins(
            y_by_segment["test"], probabilities_by_segment.get("test", [])
        ),
        "artifactHash": hashlib.sha256(artifact).hexdigest(),
        "artifactBytes": len(artifact),
    }
    return ModelTrainingResult(
        document=document,
        artifact_hash=str(document["artifactHash"]),
        artifact=artifact,
    )
