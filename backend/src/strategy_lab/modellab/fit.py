# mypy: disable-error-code="import-untyped"
# scikit-learn (optional ml extra) ships no py.typed marker; imports are lazy
# and tests skip when the extra is absent. See modellab/models.py.
"""Logistic fitting to JSON artifacts, without class weights (ML-NEXT R2).

Probabilities stay at natural prevalence: asymmetry is handled by the
decision threshold, not by distorting the fit. Optional sigmoid calibration
is fitted on purged out-of-fold predictions inside the training segment
only, never on the selection or holdout segments. Expanding chronological
folds with a sample purge gap stand in for `t1` purge only when callers pass
time-ordered rows without event times. Event callers pass aligned `event_t0`
and `event_t1` timestamps for joint-time inner-fold purging.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

from strategy_lab.modellab.artifact import LinearArtifact

__all__ = ["CalibrationReport", "fit_logistic", "oof_calibration"]


@dataclass(frozen=True, slots=True)
class CalibrationReport:
    calibrator: tuple[float, float] | None
    oof_n: int
    brier_before: float | None
    brier_after: float | None
    slope: float | None
    intercept: float | None

    def document(self) -> dict[str, object]:
        return {
            "calibrator": (
                {"a": self.calibrator[0], "b": self.calibrator[1]}
                if self.calibrator is not None
                else None
            ),
            "oofN": self.oof_n,
            "brierBefore": self.brier_before,
            "brierAfter": self.brier_after,
            "slope": self.slope,
            "intercept": self.intercept,
        }


def _sklearn() -> tuple[Any, Any, Any]:
    try:
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import StandardScaler
    except ImportError as exc:  # pragma: no cover - exercised only without the ml extra
        raise RuntimeError(
            "Logistic fitting needs the ml extra: pip install '.[ml]' in backend/"
        ) from exc
    return Pipeline, StandardScaler, LogisticRegression


def _check(rows: Sequence[Sequence[float]], targets: Sequence[int]) -> None:
    if len(rows) != len(targets) or not rows:
        raise ValueError("fit needs aligned non-empty rows and targets")
    width = len(rows[0])
    if width < 1 or any(len(row) != width for row in rows):
        raise ValueError("fit rows must share a non-empty width")
    if not all(math.isfinite(float(v)) for row in rows for v in row):
        raise ValueError("fit rows must be finite")


def fit_logistic(
    rows: Sequence[Sequence[float]],
    targets: Sequence[int],
    *,
    feature_names: Sequence[str],
    seed: int = 0,
    c_value: float = 1.0,
    sample_weight: Sequence[float] | None = None,
) -> LinearArtifact:
    """Fit unweighted L2 logistic regression; export numbers as JSON data."""
    _check(rows, targets)
    if len(feature_names) != len(rows[0]):
        raise ValueError("feature_names must align with row width")
    if len(set(targets)) < 2:
        raise ValueError("fit needs both classes; a one-class segment cannot fit")
    Pipeline, StandardScaler, LogisticRegression = _sklearn()
    import numpy as np

    # The optional NumPy extra is intentionally skipped by this project's mypy config.
    matrix: Any = np.asarray(rows, dtype=float)
    labels: Any = np.asarray(targets, dtype=int)
    weights: Any = None if sample_weight is None else np.asarray(sample_weight, dtype=float)
    pipeline = Pipeline(
        [
            ("scale", StandardScaler()),
            (
                "model",
                LogisticRegression(
                    C=c_value,
                    max_iter=1000,
                    class_weight=None,
                    random_state=seed,
                ),
            ),
        ]
    )
    pipeline.fit(matrix, labels, model__sample_weight=weights)
    scaler = pipeline.named_steps["scale"]
    model = pipeline.named_steps["model"]
    return LinearArtifact(
        feature_names=tuple(feature_names),
        means=tuple(float(v) for v in scaler.mean_),
        scales=tuple(float(v) for v in scaler.scale_),
        coefficients=tuple(float(v) for v in model.coef_[0]),
        intercept=float(model.intercept_[0]),
    )


def _brier(targets: Sequence[int], probs: Sequence[float]) -> float:
    return sum((p - y) ** 2 for y, p in zip(targets, probs, strict=True)) / len(targets)


def _logit(p: float) -> float:
    clipped = min(max(p, 1e-9), 1.0 - 1e-9)
    return math.log(clipped / (1.0 - clipped))


def _purged_event_folds(
    event_t0: Sequence[int],
    event_t1: Sequence[int],
    *,
    folds: int,
    embargo_seconds: int,
) -> tuple[tuple[tuple[int, ...], tuple[int, ...]], ...]:
    if len(event_t0) != len(event_t1) or not event_t0:
        raise ValueError("event fold timestamps must be aligned and non-empty")
    if (
        type(folds) is not int
        or folds < 2
        or type(embargo_seconds) is not int
        or embargo_seconds < 0
    ):
        raise ValueError("event folds need at least two folds and a non-negative embargo")
    for start, end in zip(event_t0, event_t1, strict=True):
        if type(start) is not int or type(end) is not int or end < start:
            raise ValueError("event fold timestamps must be integer t0/t1 pairs with t1 >= t0")

    unique_t0 = sorted(set(event_t0))
    if any(left > right for left, right in pairwise(event_t0)):
        raise ValueError("event fold rows must be sorted by non-decreasing t0")
    if len(unique_t0) < folds * 2:
        raise ValueError("event folds need at least two distinct t0 timestamps per fold")
    edges = [unique_t0[(len(unique_t0) * fold) // folds] for fold in range(folds)]
    output: list[tuple[tuple[int, ...], tuple[int, ...]]] = []
    for fold in range(1, folds):
        test_start = edges[fold]
        test_end = edges[fold + 1] if fold + 1 < folds else None
        training = tuple(
            index
            for index, (start, end) in enumerate(zip(event_t0, event_t1, strict=True))
            if start < test_start and end < test_start - embargo_seconds
        )
        validation = tuple(
            index
            for index, start in enumerate(event_t0)
            if start >= test_start and (test_end is None or start < test_end)
        )
        if not training or not validation:
            raise ValueError("event folds need non-empty past-training and later-validation rows")
        output.append((training, validation))
    return tuple(output)


def oof_calibration(
    rows: Sequence[Sequence[float]],
    targets: Sequence[int],
    *,
    feature_names: Sequence[str],
    seed: int = 0,
    folds: int = 5,
    purge: int = 4,
    sample_weight: Sequence[float] | None = None,
    force: bool = False,
    event_t0: Sequence[int] | None = None,
    event_t1: Sequence[int] | None = None,
    embargo_seconds: int = 0,
) -> tuple[LinearArtifact, CalibrationReport]:
    """Fit on all rows; diagnose calibration on expanding out-of-fold rows.

    Returns the fitted artifact (with a sigmoid calibrator attached only
    when `force` is set or the out-of-fold slope/intercept diagnostics are
    clearly off) plus the diagnostics document. The calibrator is fitted
    on out-of-fold logits only. Event callers pass actual times so each
    inner fold purges training labels that reach its calendar start.
    """
    _check(rows, targets)
    n = len(rows)
    if (event_t0 is None) != (event_t1 is None):
        raise ValueError("OOF event calibration needs both event_t0 and event_t1")
    if sample_weight is not None and len(sample_weight) != n:
        raise ValueError("sample_weight must align with rows")
    if folds < 2 or n < folds * 4:
        raise ValueError("out-of-fold calibration needs more rows per fold")
    oof_probs: list[float] = []
    oof_targets: list[int] = []
    if event_t0 is not None and event_t1 is not None:
        if len(event_t0) != n or len(event_t1) != n:
            raise ValueError("OOF event timestamps must align with rows")
        fold_indices = _purged_event_folds(
            event_t0,
            event_t1,
            folds=folds,
            embargo_seconds=embargo_seconds,
        )
    else:
        chunk = n // folds
        sample_folds: list[tuple[tuple[int, ...], tuple[int, ...]]] = []
        for fold in range(1, folds):
            train_end = fold * chunk
            test_start = min(n, train_end + purge)
            test_end = n if fold == folds - 1 else min(n, (fold + 1) * chunk + purge)
            if test_start < test_end:
                sample_folds.append((tuple(range(train_end)), tuple(range(test_start, test_end))))
        fold_indices = tuple(sample_folds)
    for train_indices, test_indices in fold_indices:
        fold_rows = [rows[index] for index in train_indices]
        fold_targets = [targets[index] for index in train_indices]
        weights_slice = (
            None if sample_weight is None else [sample_weight[index] for index in train_indices]
        )
        artifact = fit_logistic(
            fold_rows,
            fold_targets,
            feature_names=feature_names,
            seed=seed,
            sample_weight=weights_slice,
        )
        for i in test_indices:
            oof_probs.append(artifact.predict_proba(rows[i]))
            oof_targets.append(targets[i])
    if len(set(oof_targets)) < 2 or len(oof_probs) < 8:
        report = CalibrationReport(None, len(oof_probs), None, None, None, None)
        final = fit_logistic(
            rows, targets, feature_names=feature_names, seed=seed, sample_weight=sample_weight
        )
        return final, report
    _, _, LogisticRegression = _sklearn()
    import numpy as np

    # The optional NumPy extra is intentionally skipped by this project's mypy config.
    logits: Any = np.asarray([_logit(p) for p in oof_probs], dtype=float).reshape(-1, 1)
    y: Any = np.asarray(oof_targets, dtype=int)
    model = LogisticRegression(C=1e6, max_iter=1000, random_state=seed)
    model.fit(logits, y)
    slope = float(model.coef_[0][0])
    intercept = float(model.intercept_[0])
    calibrated = [1.0 / (1.0 + math.exp(-(slope * _logit(p) + intercept))) for p in oof_probs]
    brier_before = _brier(oof_targets, oof_probs)
    brier_after = _brier(oof_targets, calibrated)
    final = fit_logistic(
        rows, targets, feature_names=feature_names, seed=seed, sample_weight=sample_weight
    )
    attach = force or brier_after < brier_before
    report = CalibrationReport(
        calibrator=(slope, intercept) if attach else None,
        oof_n=len(oof_probs),
        brier_before=brier_before,
        brier_after=brier_after,
        slope=slope,
        intercept=intercept,
    )
    if attach:
        final = LinearArtifact(
            feature_names=final.feature_names,
            means=final.means,
            scales=final.scales,
            coefficients=final.coefficients,
            intercept=final.intercept,
            calibrator=(slope, intercept),
            threshold=final.threshold,
        )
    return final, report
