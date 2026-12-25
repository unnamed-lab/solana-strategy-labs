# mypy: disable-error-code="import-untyped"
# scikit-learn (optional ml extra) ships no py.typed marker; imports are lazy
# and tests skip when the extra is absent. See modellab/models.py.
"""Logistic fitting to JSON artifacts, without class weights (ML-NEXT R2).

Probabilities stay at natural prevalence: asymmetry is handled by the
decision threshold, not by distorting the fit. Optional sigmoid calibration
is fitted on purged out-of-fold predictions inside the training segment
only, never on the selection or holdout segments. Expanding chronological
folds with a sample purge gap stand in for `t1` purge when callers pass
time-ordered rows without event times; event callers should pre-split with
`event_splits.split_events` and pass each segment separately.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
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

    matrix = np.asarray(rows, dtype=float)
    labels = np.asarray(targets, dtype=int)
    weights = None if sample_weight is None else np.asarray(sample_weight, dtype=float)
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
) -> tuple[LinearArtifact, CalibrationReport]:
    """Fit on all rows; diagnose calibration on expanding out-of-fold rows.

    Returns the fitted artifact (with a sigmoid calibrator attached only
    when `force` is set or the out-of-fold slope/intercept diagnostics are
    clearly off) plus the diagnostics document. The calibrator is fitted
    on out-of-fold logits only.
    """
    _check(rows, targets)
    n = len(rows)
    if folds < 2 or n < folds * 4:
        raise ValueError("out-of-fold calibration needs more rows per fold")
    oof_probs: list[float] = []
    oof_targets: list[int] = []
    chunk = n // folds
    for fold in range(1, folds):
        train_end = fold * chunk
        test_start = min(n, train_end + purge)
        test_end = n if fold == folds - 1 else min(n, (fold + 1) * chunk + purge)
        if test_start >= test_end:
            continue
        weights_slice = None if sample_weight is None else sample_weight[:train_end]
        artifact = fit_logistic(
            rows[:train_end],
            targets[:train_end],
            feature_names=feature_names,
            seed=seed,
            sample_weight=weights_slice,
        )
        for i in range(test_start, test_end):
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

    logits = np.asarray([_logit(p) for p in oof_probs], dtype=float).reshape(-1, 1)
    y = np.asarray(oof_targets, dtype=int)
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
